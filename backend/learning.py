"""Versioned, owner-scoped reading and publishing. PDFium is serialized per process."""

from contextlib import closing
import re, json, secrets, threading, time, html
from fastapi import APIRouter, Request, HTTPException, UploadFile, Response
from fastapi.responses import FileResponse
from .storage import sql, store_doc, load_db, dump, SHARE
from .config import STORAGE_DIR
from .provider import ask, status
from .quiz_rules import study_lines

router = APIRouter()
pdf_lock = threading.Lock()
files = STORAGE_DIR / "private"
SAMPLE = "导数定义：导数是函数在某点的瞬时变化率。\n连续性：函数在某点可导，则函数在该点连续，反之不一定成立。\n幂函数求导：正整数 n 对应的幂函数 x^n 的导数为 n x^(n-1)。\n乘积法则：两个可导函数乘积的导数等于各自求导后与另一个函数乘积之和。\n反例：绝对值函数在原点连续，但左右导数分别为 -1 和 1，因此不可导。"


def parse_pdf(data):
    import pypdfium2 as pdf

    if not data.startswith(b"%PDF-"):
        raise HTTPException(422, "这不是 PDF 文件")
    rows = []
    with pdf_lock:
        try:
            with closing(pdf.PdfDocument(data)) as doc:
                if len(doc) > 300:
                    raise HTTPException(422, "请拆分为不超过 300 页的 PDF")
                for i in range(len(doc)):
                    page = doc[i]
                    text = page.get_textpage()
                    w, h = page.get_size()
                    if page.get_rotation():
                        raise HTTPException(
                            422, "请先将旋转页面转正后导入，以便准确定位"
                        )
                    raw = (
                        text.get_text_range(0, text.count_chars())
                        if text.count_chars()
                        else ""
                    )
                    for line in re.finditer(r"[^\r\n]+", raw):
                        val = line[0].strip()
                        if not val:
                            continue
                        boxes = []
                        for j in range(text.count_rects(line.start(), len(line[0]))):
                            x, y, X, Y = text.get_rect(j)
                            boxes.append([x / w, 1 - Y / h, (X - x) / w, (Y - y) / h])
                        rows.append(
                            dict(
                                id="s" + str(len(rows) + 1),
                                page=i + 1,
                                text=val,
                                boxes=boxes,
                            )
                        )
                        if len(rows) > 12000:
                            raise HTTPException(422, "资料过长，请分章导入")
                    text.close()
                    page.close()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(422, "PDF 已加密或无法读取，请解密或重新导出") from exc
    if not rows:
        raise HTTPException(422, "未找到文字层；暂不支持扫描件或图片 OCR")
    return rows


def document(title, text, attrs, rows=None):
    sources = rows or [
        dict(id=f"s{i + 1}", text=t.strip(), page=None, boxes=[])
        for i, t in enumerate(text.splitlines())
        if t.strip()
    ]
    points = [
        dict(
            id="k" + s["id"],
            name=re.split("[：:。]", s["text"])[0][:20],
            source=s["id"],
            quote=s["text"][:150],
            parent="",
        )
        for s in sources[:80]
    ]
    fields = {
        k: str(attrs.get(k, "") or "")[:150]
        for k in ("grade", "tags", "chapter", "subject", "type")
    }
    return dict(
        id=secrets.token_hex(12),
        version=1,
        title=title[:120],
        sources=sources,
        points=points,
        summary="",
        supplement="",
        practice="",
        position=0,
        favorite=False,
        **fields,
    )


def legacy(uid):
    from .app import _CONCEPT_KW

    db = load_db()
    owned = db["users"].get(uid, {}).get("owned", [])
    for n in db["notes"]:
        nid = n["id"]
        if nid in db.get("packages", {}) or (
            n["authorUid"] != uid and nid not in owned
        ):
            continue
        raw = (
            db.get("practiceTexts", {}).get(nid, "")
            if "hasPractice" in n
            else n.get("content", "")
        )
        points, examples = study_lines(raw, _CONCEPT_KW)
        text = "\n".join(points + [f"例：{q} 解：{a}" for q, a in examples])
        if text:
            d = document(n["title"], text, n)
            d.update(id="note-" + nid, origin=nid, readonly=True)
            yield d


def fetch(uid, mid, v=0):
    if mid == "demo":
        d = document(
            "高数 · 导数与连续性", SAMPLE, {"subject": "高等数学", "chapter": "第二章"}
        )
        d.update(id="demo", readonly=True)
        return d
    if not isinstance(mid, str):
        raise HTTPException(422, "资料编号不正确")
    if mid.startswith("note-"):
        for d in legacy(uid):
            if d["id"] == mid:
                return d
    with sql() as c:
        row = c.execute(
            "select data from docs where owner=? and id=?", (uid, mid)
        ).fetchone()
        if row and v:
            row = c.execute(
                "select data from versions where doc=? and v=?", (mid, v)
            ).fetchone()
        if not row:
            raise HTTPException(404, "资料不存在或未授权")
        return json.loads(row[0])


def package(db, uid, note, p):
    d = fetch(uid, p["materialId"])
    if d.get("origin") or d.get("readonly") or p.get("share") is not True:
        raise HTTPException(403, "只能分享自己的资料，且需要确认授权")
    if p.get("version") != d["version"]:
        raise HTTPException(409, "内容已更新，请重新预览")
    db.setdefault("packages", {})[note["id"]] = {"doc": d["id"], "v": d["version"]}
    note.update(
        package=True,
        hasPractice=bool(d["points"]),
        organized=bool(d["summary"]),
        examples=bool(d["practice"]),
    )


def brief(d):
    return {
        k: d[k]
        for k in (
            "id",
            "version",
            "title",
            "subject",
            "chapter",
            "grade",
            "type",
            "tags",
            "favorite",
            "origin",
            "position",
            "readonly",
        )
        if k in d
    } | {
        "pages": max([x["page"] or 1 for x in d["sources"]] or [1]),
        "pdf": bool(d.get("pdf")),
        "count": len(d["points"]),
    }


@router.get("/api/v1/materials")
@router.get("/api/materials")
def catalog(request: Request):
    uid = request.state.uid
    with sql() as c:
        ds = [
            json.loads(x[0])
            for x in c.execute(
                "select data from docs where owner=? order by rowid desc", (uid,)
            )
        ]
        published = {
            k: v["doc"]
            for k, v in load_db().get("packages", {}).items()
            if any(d["id"] == v["doc"] for d in ds)
        }
    ds.extend(legacy(uid))
    data = [brief(d) for d in ds]
    if request.url.path == "/api/materials":
        for b, d in zip(data, ds):
            b["content"] = "\n".join(x["text"] for x in d["sources"])
    return {"materials": data, "published": published}


@router.post("/api/v1/materials")
@router.post("/api/materials")
def create(request: Request, p: dict):
    text = str(p.get("content", "")).strip()
    title = str(p.get("title", "")).strip()
    if not title or not text or len(text) > 200000:
        raise HTTPException(422, "请填写标题和正文（最多 20 万字）")
    d = document(title, text, p)
    with sql(True) as c:
        store_doc(c, request.state.uid, d)
    return {"material": d, "ok": True}


@router.post("/api/v1/materials/pdf")
def upload(request: Request, file: UploadFile):
    data = file.file.read(10485761)
    if len(data) > 10485760:
        raise HTTPException(413, "PDF 不能超过 10 MB")
    d = document(
        (file.filename or "资料.pdf")[:-4], "", {"type": "PDF"}, parse_pdf(data)
    )
    files.mkdir(exist_ok=True)
    d["pdf"] = secrets.token_hex(16) + ".pdf"
    with (files / d["pdf"]).open("xb") as out:
        out.write(data)
    with sql(True) as c:
        store_doc(c, request.state.uid, d)
    return {"material": d}


@router.get("/api/v1/materials/{mid}")
def get_material(request: Request, mid: str, v: int = 0):
    return fetch(request.state.uid, mid, v)


@router.get("/api/v1/sources/{mid}")
def source(request: Request, mid: str, page: int = 0):
    import pypdfium2 as pdf, io

    d = fetch(request.state.uid, mid)
    if not d.get("pdf"):
        return d["sources"]
    path = files / d["pdf"]
    if not page:
        return FileResponse(
            path, filename="LuxLearn.pdf", headers={"Cache-Control": "private,no-store"}
        )
    with pdf_lock, closing(pdf.PdfDocument(str(path))) as doc:
        if not 1 <= page <= len(doc):
            raise HTTPException(404, "页码不存在")
        pg = doc[page - 1]
        out = io.BytesIO()
        pg.render(scale=1800 / max(pg.get_size())).to_pil().save(out, "PNG")
    return Response(
        out.getvalue(),
        media_type="image/png",
        headers={"Cache-Control": "private,no-store"},
    )


@router.get("/api/v1/materials/{mid}/export")
def export(request: Request, mid: str, format: str = "json", v: int = 0):
    d = fetch(request.state.uid, mid, v)
    if format == "json":
        return {
            k: x for k, x in d.items() if k in SHARE + ("id", "version") and k != "pdf"
        }
    text = (
        [
            "# " + d["title"],
            d["summary"],
            "## AI 补充",
            d["supplement"],
            "## 例题",
            d["practice"],
            "## 知识点",
        ]
        + [f"{x['id']} {x['name']} → {x['source']}" for x in d["points"]]
        + ["## 原文"]
        + [f"[{x['id']} · {x['page'] or '段落'}] {x['text']}" for x in d["sources"]]
    )
    return Response("\n\n".join(text), media_type="text/markdown")


def checked(points, d):
    src = {x["id"]: x["text"] for x in d["sources"]}
    out = []
    seen = set()
    if not isinstance(points, list):
        return []
    for x in points[:150]:
        if not isinstance(x, dict):
            continue
        sid = str(x.get("source", ""))
        quote = str(x.get("quote", "")).strip()
        name = str(x.get("name", "")).strip()[:60]
        if not name or not quote or quote not in src.get(sid, ""):
            continue
        kid = str(x.get("id", "k" + sid))
        if not re.fullmatch("[a-zA-Z0-9_-]{1,60}", kid) or kid in seen:
            continue
        seen.add(kid)
        out.append(
            dict(
                id=kid,
                name=name,
                quote=quote,
                source=sid,
                parent=str(x.get("parent", "")),
            )
        )
    for x in out:
        if x["parent"] not in seen or x["parent"] == x["id"]:
            x["parent"] = ""
    return out


@router.patch("/api/v1/materials/{mid}")
def update(request: Request, mid: str, p: dict):
    uid = request.state.uid
    d = fetch(uid, mid)
    if d.get("readonly"):
        raise HTTPException(403, "只读资料")
    if d["version"] != p.get("version"):
        raise HTTPException(409, "请重新打开最新版本")
    for k in (
        "title",
        "subject",
        "grade",
        "tags",
        "chapter",
        "summary",
        "supplement",
        "practice",
        "description",
    ):
        if k in p:
            d[k] = str(p[k]).strip()[
                : (50000 if k in ("summary", "supplement", "practice") else 150)
            ]
    if not d["title"]:
        raise HTTPException(422, "请输入标题")
    if "points" in p:
        pts = checked(p["points"], d)
        if not pts or len(pts) != len(p["points"]):
            raise HTTPException(422, "有知识点缺少可核对的引用")
        parents = {k["id"]: k["parent"] for k in pts}
        for k in parents:
            seen = set()
            while k:
                if k in seen:
                    raise HTTPException(422, "上级关联不能形成循环")
                seen.add(k)
                k = parents[k]
        d["points"] = pts
    if "favorite" in p:
        d["favorite"] = bool(p["favorite"])
    if type(p.get("position")) == int:
        d["position"] = max(0, min(len(d["sources"]) - 1, p["position"]))
    with sql(True) as c:
        if set(p) <= {"version", "favorite", "position"}:
            if not c.execute(
                "update docs set data=? where owner=? and id=? and version=?",
                (dump(d), uid, mid, d["version"]),
            ).rowcount:
                raise HTTPException(409, "请刷新")
        else:
            d["version"] += 1
            store_doc(c, uid, d)
    return d


@router.post("/api/materials/{mid}/delete")
def archive(request: Request, mid: str):
    with sql(True) as c:
        if not c.execute(
            "update docs set owner=? where id=? and owner=?",
            ("archive:" + request.state.uid, mid, request.state.uid),
        ).rowcount:
            raise HTTPException(404, "未找到资料")
    return {"ok": True}


@router.post("/api/v1/materials/{mid}/organize")
def organize(request: Request, mid: str, p: dict):
    d = fetch(request.state.uid, mid)
    start = p.get("start", 1)
    end = p.get("end", len(d["sources"]))
    if (
        type(start) != int
        or type(end) != int
        or not 1 <= start <= end <= len(d["sources"])
    ):
        raise HTTPException(422, "请选择有效段落范围")
    sources = d["sources"][start - 1 : end]
    text = "\n".join(x["id"] + " " + x["text"] for x in sources)
    if not text or len(text) > 20000:
        raise HTTPException(422, "请选择有效段落范围（含引用编号不超过 2 万字）")
    obj = ask(
        '整理材料，输出 {title,subject,chapter,grade,tags:字符串,summary:Markdown重点、公式、易错点、复习建议,supplement:明确的课外补充,practice:例题及答案,description:商品简介,points:[{id:"ks1",source:"s1",quote:逐字摘录,name:知识点名,parent:上级知识点id或空串}]}。严格复制引用。',
        text,
        p.get("consent") is True,
        3200,
        long=True,
    )
    pts = checked(obj.get("points"), dict(d, sources=sources))
    if pts and isinstance(obj.get("summary"), str) and obj["summary"].strip():
        ans = {
            k: str(obj[k])
            for k in (
                "title",
                "subject",
                "chapter",
                "grade",
                "tags",
                "summary",
                "supplement",
                "practice",
                "description",
            )
            if obj.get(k)
        }
        return dict(ans, points=pts, engine="DeepSeek · 核对后保存")
    pts = [
        dict(
            id="k" + s["id"],
            name=re.split("[：:。]", s["text"])[0][:20],
            quote=s["text"][:150],
            source=s["id"],
            parent="",
        )
        for s in sources[:80]
    ]
    return {
        "engine": "本地摘录 · 未使用有效 AI 结果",
        "points": pts,
        "summary": "## 原文摘录\n" + "\n".join("- " + x["quote"] for x in pts),
        "subject": d["subject"]
        or ("高等数学" if re.search("导数|极限|微分", text) else "未分类"),
    }


@router.post("/api/v1/render")
def render(p: dict):
    from markdown_it import MarkdownIt
    from latex2mathml.converter import convert

    text = str(p.get("text", ""))[:50000]
    formulas = []

    def math(m):
        try:
            import xml.etree.ElementTree as et

            root = et.fromstring(convert(m.group(1)))
            for el in root.iter():
                if not re.fullmatch(
                    r"(?:\{http://www.w3.org/1998/Math/MathML\})?m[a-z]+", el.tag
                ):
                    raise ValueError()
                el.tag = el.tag.split("}")[-1]
                el.attrib.clear()
            formulas.append(et.tostring(root, encoding="unicode"))
            return "LUXFORMULA" + str(len(formulas) - 1) + "END"
        except Exception:
            return m[0]

    text = re.sub(r"\${1,2}([^$\n]{1,300})\${1,2}", math, text)
    result = (
        MarkdownIt("commonmark", {"html": False})
        .disable(["image", "link", "autolink"])
        .render(text)
    )
    for i, f in enumerate(formulas):
        result = result.replace(f"LUXFORMULA{i}END", f)
    return {"html": result}


@router.get("/api/v1/ai/status")
@router.get("/api/ai/settings")
def ai_state():
    state = status()
    return dict(
        state,
        managed=dict(state, desc="知光 AI · " + state["state"]),
        personal={"desc": "仅服务器配置"},
    )


@router.post("/api/ai/polish")
@router.post("/api/materials/classify")
@router.post("/api/materials/ask")
@router.post("/api/materials/quiz")
@router.post("/api/ai/chat_ds")
@router.post("/api/v1/assistant")
def assistant(request: Request, p: dict):
    uid = request.state.uid
    action = request.url.path.split("/")[-1]
    question = str(p.get("question", ""))[:2000]
    text = str(p.get("content") or p.get("text") or "")
    if "messages" in p:
        text = dump(p["messages"][-5:])
    mid = p.get("materialId")
    sources = []
    if mid:
        d = fetch(uid, mid)
        sources = d["sources"]
        if p.get("source"):
            sources = [x for x in sources if x["id"] == p["source"]]
        text = "\n".join(x["id"] + " " + x["text"] for x in sources)
    if len(text) > 20000:
        raise HTTPException(422, "请选择更短的原文段落")
    prompts = {
        "polish": "润色商品简介",
        "classify": "推荐学科和章节，增加subject、chapter字段",
        "quiz": "按资料出三道带答案的选择题",
        "chat_ds": "检查学习打卡，首行仅写通过或不通过，下一行简要说明。",
    }
    purpose = prompts.get(
        action,
        "根据资料回答。资料不足时说明，不编造引用。若用户要求提示，先给线索和追问，不给答案。",
    )
    obj = ask(
        purpose + " 输出 {reply:中文回答,source:依据编号,quote:原文逐字摘录}。",
        text + "\n问题：" + question,
        p.get("consent") is True,
        1200,
        low=p.get("low") is True,
    )
    quote = str(obj.get("quote", ""))
    ref = next(
        (
            s
            for s in sources
            if quote and quote in s["text"] and s["id"] == obj.get("source")
        ),
        None,
    )
    if obj.get("reply") and (not mid or ref):
        return dict(
            reply=str(obj["reply"]),
            engine="DeepSeek",
            source=ref and ref["id"],
            quote=quote if ref else "",
            subject=str(obj.get("subject", "")),
            chapter=str(obj.get("chapter", "")),
        )
    if action == "chat_ds":
        raise HTTPException(503, "本次按本地规则检查")
    if sources:
        s = next((x for x in sources if x["text"][:3] in question), sources[0])
        return dict(
            reply="先找出这句话的条件和结论，再想想逆命题是否成立。",
            engine="本地提示",
            quote=s["text"],
            source=s["id"],
        )
    return dict(
        reply=text
        if action == "polish"
        else "本次未获得可靠回答。可以选择一段原文，或打开知识光谱进行练习。",
        engine="本地备用",
    )
