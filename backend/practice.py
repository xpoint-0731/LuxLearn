"""Evidence-bound practice. A paper is immutable after its first submission."""

import json, time, re, random, secrets
from datetime import date
from fastapi import APIRouter, Request, HTTPException
from .learning import fetch, ask
from .provider import notice
from .exercises import local_question
from .storage import sql, read, write, dump
from .quiz_rules import scalar
from .study_light import record_quiz_day

router = APIRouter()
KINDS = ("单选", "判断", "填空", "简答", "计算")


def mastery(h):
    a = [x for x in h if x is not None][-5:]
    if not a:
        return "未学习"
    if len(a) < 3:
        return "练习不足"
    return "逐步掌握" if a[-1] and sum(a) / len(a) >= 0.8 else "待复习"


def history(c, uid, mid):
    return [
        dict(json.loads(x["detail"]), id=x["id"], ts=x["ts"])
        for x in c.execute(
            "select * from attempts where owner=? and doc=? order by id", (uid, mid)
        )
    ]


def spectrum(c, uid, d):
    h = history(c, uid, d["id"])
    out = []
    for k in d["points"]:
        log = [x for x in h if x["kp"] == k["id"]]
        a = [x["correct"] for x in log if x["correct"] is not None][-5:]
        out.append(
            dict(k, state=mastery(a), total=len(a), right=sum(a), history=log[-10:])
        )
    return out


@router.get("/api/v1/knowledge/{mid}")
def graph(request: Request, mid: str):
    uid = request.state.uid
    d = fetch(uid, mid)
    with sql() as c:
        return spectrum(c, uid, d)


@router.get("/api/v1/review")
def review(request: Request):
    with sql() as c:
        rows = c.execute(
            "select id,detail,ts from attempts where owner=? order by id desc",
            (request.state.uid,),
        )
        return [dict(json.loads(x["detail"]), id=x["id"], ts=x["ts"]) for x in rows]


def ai_questions(pts, kinds, level, count, previous, consent):
    prompt = (
        "生成"
        + str(count)
        + "道难度"
        + str(level)
        + "/3的"
        + ",".join(kinds)
        + "题。输出 {questions:[{kp:知识点id,kind:题型,stem:题干,options:字符串数组,answer:字符串,explanation:解析,quote:逐字摘录}]}。单选和判断的答案为选项全文；计算只给单值。考查理解、应用和推理，题干条件完整。禁用原文挖空、背句、猜词。单选四个不同且有迷惑性的同类选项，判断仅正确/错误，计算和填空只收单个数字答案，简答列评分点。解析须给推理步骤。按指定知识点出题，变式必须改变条件或数值。"
    )
    selected = []
    size = 0
    for k in pts:
        size += len(dump(k))
        if size > 19000:
            raise HTTPException(422, "知识点过多，请缩小练习范围")
        selected.append(k)
    result = ask(
        prompt,
        dump({"knowledge": selected, "old": previous}),
        consent,
        min(4500, 600 * count + 400),
        long=count >= 5,
    )
    out = []
    if not isinstance(result.get("questions"), list):
        return out
    for q in result["questions"][:count]:
        if not isinstance(q, dict):
            continue
        k = next((x for x in selected if x["id"] == q.get("kp")), None)
        opts = q.get("options") or []
        if (
            not k
            or q.get("kind") not in kinds
            or not all(
                isinstance(q.get(f), str) and q[f].strip()
                for f in ("stem", "answer", "explanation", "quote")
            )
        ):
            continue
        if (
            re.search(r"补全原文|原文填空|根据原文填|_{2,}|填入下列空白", q["stem"])
            or len(q["stem"]) < 9
            or len(q["explanation"]) < 8
            or (
                q["kind"] in ("填空", "计算")
                and not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", q["answer"])
            )
            or q["quote"] not in k["quote"]
            or len(q["quote"]) < 4
            or q["stem"] == previous
            or any(x["stem"] == q["stem"] for x in out)
        ):
            continue
        if q["kind"] in ("单选", "判断"):
            if (
                not isinstance(opts, list)
                or not all(isinstance(x, str) for x in opts)
                or any(not x.strip() for x in opts)
                or len(opts) != len(set(x.strip() for x in opts))
                or (q["kind"] == "单选" and len(opts) != 4)
                or (q["kind"] == "判断" and set(opts) != {"正确", "错误"})
                or q["answer"] not in opts
            ):
                continue
        else:
            opts = []
        out.append(
            {f: q[f] for f in ("kp", "kind", "stem", "answer", "explanation", "quote")}
            | dict(options=opts, source=k["source"])
        )
    return out


@router.post("/api/v1/practice")
def generate(request: Request, p: dict):
    uid = request.state.uid
    mid = p.get("mid", "demo")
    d = fetch(uid, mid)
    level = p.get("level", 1)
    count = p.get("count", 5)
    kinds = p.get("kinds") or list(KINDS)
    if (
        count not in (3, 5, 10)
        or level not in (1, 2, 3)
        or not isinstance(kinds, list)
        or any(x not in KINDS for x in kinds)
    ):
        raise HTTPException(422, "请检查练习设置")
    previous = ""
    old = None
    kp = p.get("kp")
    items = []
    if p.get("retry"):
        with sql() as c:
            row = c.execute(
                "select detail from attempts where id=? and owner=? and doc=?",
                (p["retry"], uid, mid),
            ).fetchone()
        if not row:
            raise HTTPException(404, "未找到作答记录")
        old = json.loads(row[0])
        kp = old["kp"]
        previous = old["stem"]
        count = 1
        if not p.get("variant"):
            items = [
                {
                    k: old[k]
                    for k in (
                        "kp",
                        "kind",
                        "stem",
                        "answer",
                        "explanation",
                        "quote",
                        "options",
                        "source",
                    )
                }
            ]
    pts = [k for k in d["points"] if not kp or k["id"] == kp]
    if not pts:
        raise HTTPException(422, "暂无可出题的知识点，请先整理资料")
    msg = ""
    if old:
        level = old.get("level", 1)
        kinds = [old["kind"]]
        if items:
            items[0].update(engine="错题重做", feedback=old.get("feedback", {}))
    if not items and p.get("consent") is True:
        items = ai_questions(pts, kinds, level, count, previous, True)
        for q in items:
            q["engine"] = "DeepSeek"
        if len(items) < count:
            msg = notice(
                "部分题目未通过引用、题型或质量检查。"
                if items
                else "没有收到通过质量与原文核对的题目。"
            )
    offset = random.randrange(28)
    if len(items) < count:
        for i in range(max(32, len(pts) * len(kinds)) * count):
            k = pts[i % len(pts)]
            kind = kinds[(i % len(pts) + i // len(pts)) % len(kinds)]
            q = local_question(
                k, kind, level, offset + i % len(pts) + i // len(pts), previous
            )
            if q and not any(
                x["stem"].split(" 有同学")[0].removesuffix("（填一个数）")
                == q["stem"].split(" 有同学")[0].removesuffix("（填一个数）")
                for x in items
            ):
                q["engine"] = "本地题库"
                items.append(q)
            if len(items) == count:
                break
    if not items:
        raise HTTPException(
            422, msg + "当前资料不足以生成这种题型，请改选简答或补充例题。"
        )
    engine = " + ".join(dict.fromkeys(q["engine"] for q in items))
    for i, q in enumerate(items):
        q.update(qid=str(i), retry=p.get("retry"), level=level)
    pid = secrets.token_hex(12)
    with sql(True) as c:
        c.execute(
            "insert into papers values(?,?,?,?,?,null)",
            (pid, uid, mid, d["version"], dump(items)),
        )
    return {
        "id": pid,
        "engine": engine,
        "requested": count,
        "notice": msg,
        "questions": [
            {k: x[k] for k in ("qid", "kind", "stem", "options", "engine")}
            for x in items
        ],
    }


@router.post("/api/v1/practice/{pid}/submit")
def submit(request: Request, pid: str, p: dict):
    uid = request.state.uid
    with sql() as c:
        row = c.execute(
            "select * from papers where id=? and owner=?", (pid, uid)
        ).fetchone()
    if not row:
        raise HTTPException(404, "未找到练习")
    if row["result"]:
        return json.loads(row["result"])
    questions = json.loads(row["questions"])
    answers = p.get("answers", {})
    mid = row["doc"]
    d = fetch(uid, mid, row["v"])
    result = []
    if not isinstance(answers, dict) or not all(
        isinstance(answers.get(q["qid"]), str)
        and 0 < len(answers[q["qid"]].strip()) <= 1000
        for q in questions
    ):
        raise HTTPException(422, "请答完本组后再交卷，每题最多 1000 字")
    short = [{**q, "user": answers[q["qid"]]} for q in questions if q["kind"] == "简答"]
    extra = ask(
        "根据摘录辅助评阅简答，指出遗漏条件，不判定掌握度。返回 {comments:{题号qid:评语}}",
        dump(short),
        bool(short) and p.get("consent") is True,
        1200,
        low=True,
    ).get("comments", {})
    with sql(True) as c:
        previous = c.execute("select result from papers where id=?", (pid,)).fetchone()[
            0
        ]
        if previous:
            return json.loads(previous)
        for q in questions:
            a = answers[q["qid"]].strip()
            ref = q["answer"]
            kind = q["kind"]
            judge = "本地判分"
            comment = ""
            if kind == "简答":
                ok = None
                comment = extra.get(q["qid"], "") if isinstance(extra, dict) else ""
                if not isinstance(comment, str):
                    comment = ""
                if comment:
                    judge = "AI 辅助评阅 · 自查"
            elif kind == "计算" or (kind == "填空" and scalar(ref) is not None):
                ok = (
                    scalar(a) == scalar(ref)
                    if scalar(ref) is not None and scalar(a) is not None
                    else None
                )
            else:
                ok = a == ref.strip()
            tag = {
                "单选": "概念混淆",
                "填空": "条件遗漏",
                "判断": "条件遗漏",
                "计算": "计算错误",
                "简答": "表达不完整",
            }[kind]
            feedback = q.get("feedback", {})
            if not ok and a in feedback:
                tag = feedback[a]
            elif kind == "计算" and "公式" in q["quote"]:
                tag = "公式误用"
            item = dict(
                q,
                pointName=next(
                    (k["name"] for k in d["points"] if k["id"] == q["kp"]), q["kp"]
                ),
                mid=mid,
                title=d["title"],
                subject=d["subject"],
                given=a,
                correct=ok,
                judge=judge,
                comment=str(comment),
                reason="回答正确" if ok else "请自查" if ok is None else "可能：" + tag,
            )
            cur = c.execute(
                "insert into attempts(owner,doc,kp,correct,detail,ts) values(?,?,?,?,?,?)",
                (uid, mid, q["kp"], ok, dump(item), time.time()),
            )
            item["id"] = cur.lastrowid
            result.append(item)
        db = read(c)
        u = db["users"][uid]
        record_quiz_day(u, date.today().isoformat())
        valid = [x for x in result if x["correct"] is not None]
        reward = (
            round(30 * sum(x["correct"] for x in valid) / len(valid))
            if valid and not questions[0].get("retry")
            else 0
        )
        u["points"] += reward
        write(c, db)
        payload = dict(
            results=result,
            notice=notice("部分简答未获有效评语，请自行核对。")
            if short
            and p.get("consent") is True
            and any(x["kind"] == "简答" and not x["comment"] for x in result)
            else "",
            reward=reward,
            valid=len(valid),
            right=sum(x["correct"] for x in valid),
        )
        c.execute("update papers set result=? where id=?", (dump(payload), pid))
        return payload
