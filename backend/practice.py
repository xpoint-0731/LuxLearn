"""Evidence-bound practice. A paper is immutable after its first submission."""

import json
import random
import re
import secrets
import time
from datetime import date

from fastapi import APIRouter, HTTPException, Request

from .clarity import distinct_options, fingerprint, is_change, valid_code
from .exercises import local_question
from .learning import ask, fetch
from .provider import notice
from .quiz_rules import scalar
from .storage import dump, read, sql, write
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
        + "题。输出 {questions:[{kp:知识点id,kind:题型,stem:题干,options:字符串数组,answer:字符串,explanation:解析,quote:逐字摘录}]}。单选和判断的答案为选项全文；计算只给单值。考查理解、应用和推理，题干条件完整。禁用原文挖空、背句、猜词。单选四个不同且有迷惑性的同类选项，判断仅正确/错误，计算和填空只收单个数字答案，简答列评分点。解析须给推理步骤。按指定知识点出题，变式必须改变条件或数值。代码题必须把程序独立放入 ```python 换行代码换行``` 围栏，保留缩进。没有 print 不得问打印结果。单选须有且仅有一个正确答案，所有选项格式一致，禁止包含解析、同义答案和选项编号。数学公式用 $...$。"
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
            or not valid_code(q["stem"])
            or not is_change(previous, q["stem"])
            or any(fingerprint(x["stem"]) == fingerprint(q["stem"]) for x in out)
        ):
            continue
        if q["kind"] in ("单选", "判断"):
            if (
                not isinstance(opts, list)
                or not all(isinstance(x, str) for x in opts)
                or any(not x.strip() for x in opts)
                or not distinct_options(opts)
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
    family_stems = set()
    old = None
    kp = p.get("kp")
    items = []
    if p.get("variant") and not p.get("retry"):
        raise HTTPException(422, "变式须从已答错的题目发起")
    if p.get("retry"):
        if type(p["retry"]) is not int:
            raise HTTPException(422, "作答编号不正确")
        with sql() as c:
            row = c.execute(
                "select detail from attempts where id=? and owner=? and doc=?",
                (p["retry"], uid, mid),
            ).fetchone()
        if not row:
            raise HTTPException(404, "未找到作答记录")
        old = json.loads(row[0])
        if old.get("correct") is not False:
            raise HTTPException(422, "请从有效错题发起验证")
        kp = old["kp"]
        previous = old["stem"]
        count = 1
        if p.get("variant"):
            # Compare with the root and all submitted siblings, even when retrying a failed variant.
            root = old.get("rootAttempt") or p["retry"]
            with sql() as c:
                family_stems = {
                    r[0]
                    for r in c.execute(
                        """select json_extract(detail,'$.stem') from attempts
                           where owner=? and doc=? and kp=?
                           and (id=? or json_extract(detail,'$.rootAttempt')=?)""",
                        (uid, mid, kp, root, root),
                    )
                }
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
    if old and not any(
        k["source"] == old["source"] and old["quote"] in k["quote"] for k in pts
    ):
        raise HTTPException(409, "原知识点或引用已更新，请回到原文重新练习。")

    def unused(stem):
        return all(is_change(seen, stem) for seen in family_stems)

    if not items and p.get("consent") is True:
        items = [
            q
            for q in ai_questions(pts, kinds, level, count, previous, True)
            if unused(q["stem"])
        ]
        for q in items:
            q["engine"] = "DeepSeek"
        if len(items) < count:
            msg = notice(
                "部分题目未通过引用、题型或质量检查。"
                if items
                else "没有收到通过质量与原文核对的题目。"
            )
    offset = random.randrange(28)
    # One pass per point before repeating. Rank alternatives within each point,
    # not across the whole document: even long imports stay bounded.
    if len(pts) > count and not old:
        # Keep the introductory point; rotate the rest instead of always
        # omitting the last chapters in a short exercise.
        split = 1 + offset % (len(pts) - 1)
        pts = pts[:1] + pts[split:] + pts[1:split]
    used_points = {q["kp"] for q in items}
    used_templates = set()
    seen = {fingerprint(q["stem"]) for q in items}
    for cycle in range(count):
        if len(items) >= count:
            break
        start_size = len(items)
        for pos, k in enumerate(pts):
            if not cycle and k["id"] in used_points:
                continue
            candidates = {}
            for step in range(32 if old else max(12, 3 * len(kinds))):
                idx = offset + pos + cycle + (step if old else step // len(kinds))
                kind = kinds[(pos + cycle + step) % len(kinds)]
                q = local_question(k, kind, level, idx, previous,
                                   old.get("template") if old else None)
                if not q or not unused(q["stem"]) or fingerprint(q["stem"]) in seen:
                    continue
                category = q["template"]
                if category in used_templates and count == 3:
                    continue
                candidates.setdefault(category, q)
                if category not in used_templates:
                    break
            if not candidates:
                continue
            q = min(candidates.values(), key=lambda v: v["template"] in used_templates)
            seen.add(fingerprint(q["stem"]))
            used_templates.add(q["template"])
            q["engine"] = "本地题库"
            items.append(q)
            if len(items) == count:
                break
        if len(items) == start_size and cycle:
            break
    if not items and old:
        raise HTTPException(
            422,
            msg
            + "未找到条件确实不同的变式，原题仍保留。可尝试授权 AI 或补充同一知识点的例题。",
        )
    if not items:
        raise HTTPException(
            422, msg + "当前资料不足以生成这种题型，请改选简答或补充例题。"
        )
    engine = " + ".join(dict.fromkeys(q["engine"] for q in items))
    for i, q in enumerate(items):
        q.update(
            qid=str(i),
            retry=p.get("retry"),
            level=level,
            mode=("variant" if p.get("variant") else "redo") if old else "new",
            rootAttempt=(old.get("rootAttempt") or p["retry"]) if old else None,
        )
        if q["options"]:
            q["optionIds"] = [secrets.token_hex(5) for _ in q["options"]]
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
            {
                k: x[k]
                for k in (
                    "qid",
                    "kind",
                    "stem",
                    "options",
                    "engine",
                    "mode",
                    "optionIds",
                )
                if k in x
            }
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
    grade_requested = p.get("consent") is True and any(
        q["kind"] == "简答" for q in questions
    )
    with sql(True) as c:
        previous = c.execute("select result from papers where id=?", (pid,)).fetchone()[
            0
        ]
        if previous:
            return json.loads(previous)
        for q in questions:
            a = answers[q["qid"]].strip()
            if q.get("optionIds") and p.get("format") == "option-id":
                if a not in q["optionIds"]:
                    raise HTTPException(422, "请选择本题的一个选项")
                a = q["options"][q["optionIds"].index(a)].strip()
            ref = q["answer"]
            kind = q["kind"]
            judge = "本地判分"
            comment = ""
            if kind == "简答":
                ok = None
                judge = "简答自查"
            elif kind == "计算" or (kind == "填空" and scalar(ref) is not None):
                ok = (
                    scalar(a) == scalar(ref)
                    if scalar(ref) is not None and scalar(a) is not None
                    else None
                )
            else:
                ok = a == ref.strip()
                if kind == "单选" and not distinct_options(q["options"]):
                    ok = None
                    judge = "存疑选项 · 不计分"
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
                paperId=pid,
                mid=mid,
                title=d["title"],
                subject=d["subject"],
                given=a,
                correct=ok,
                judge=judge,
                comment=str(comment),
                reason=(
                    "变式验证通过"
                    if q.get("mode") == "variant"
                    else "已订正 · 还可验证"
                    if q.get("mode") == "redo"
                    else "回答正确"
                )
                if ok
                else "请自查"
                if ok is None
                else "可能：" + tag,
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
            reward=reward,
            valid=len(valid),
            right=sum(x["correct"] for x in valid),
        )
        # Commit answers and rewards once, before any external call.
        grading_summary(payload, grade_requested, "评阅尚未完成，请稍后查看简答记录。")
        if grade_requested:
            ticket = reserve(c, pid)
        c.execute("update papers set result=? where id=?", (dump(payload), pid))
    if grade_requested:
        return grade_saved(uid, pid, ticket, result)
    return payload


def grading_summary(payload, requested, message):
    short = [x for x in payload["results"] if x["kind"] == "简答"]
    graded = sum(bool(x.get("comment")) for x in short)
    payload.update(
        aiRequested=requested, aiTotal=len(short), aiGraded=graded, notice=""
    )
    if len(short) > graded:
        payload["notice"] = (
            message if requested else "未授权批改，简答作答未发送给 DeepSeek。"
        )


def reserve(c, pid):
    # Short-lived lease prevents parallel paid requests, including across workers.
    ticket = secrets.token_hex(12)
    now = time.time()
    c.execute("delete from grading where pid=? and expires<?", (pid, now))
    if not c.execute(
        "insert or ignore into grading values(?,?,?)", (pid, ticket, now + 180)
    ).rowcount:
        raise HTTPException(409, "这组简答正在批改，请稍后查看简答记录。")
    return ticket


def grade_comments(items):
    # Opaque, non-positional labels avoid attaching one-based replies to the wrong answer.
    inputs = [
        dict(
            qid="Q" + x["qid"],
            stem=x["stem"],
            quote=x["quote"],
            reference=x["answer"],
            scoring=x["explanation"],
            user=x["given"],
        )
        for x in items
    ]
    raw = ask(
        "逐题批改简答。对照题干、摘录与参考评分点，判断作答正确、部分正确、错误或依据不足。"
        "指出具体命中点或错误，给出一条可操作的改进建议。每题只写一条不超过180字的中文评语。"
        '只返回 JSON，格式 {"comments":{"Q2":"评语"}}。键必须逐字使用每题的 qid，不能重新编号。',
        dump(inputs),
        True,
        1000 + 420 * len(items),
        low=True,
    )
    comments = raw.get("comments") if isinstance(raw, dict) else None
    valid = {}
    if not isinstance(comments, dict) or not comments.keys() <= {
        x["qid"] for x in inputs
    }:
        return valid
    for x in items:
        value = comments.get("Q" + x["qid"])
        if isinstance(value, dict):
            value = value.get("comment") or value.get("feedback")
        if isinstance(value, str) and 0 < len(value.strip()) <= 600:
            valid[x["id"]] = value.strip()
    return valid


def grade_saved(uid, pid, ticket, rows):
    pending = [x for x in rows if x["kind"] == "简答" and not x.get("comment")]
    try:
        comments = grade_comments(pending)
        message = (
            notice("部分简答未收到有效评语，请核对答案或手动补评。")
            if len(comments) < len(pending)
            else "还有其他简答未批改。"
        )
        with sql(True) as c:
            row = c.execute(
                "select result from papers join grading on papers.id=grading.pid where owner=? and pid=? and ticket=?",
                (uid, pid, ticket),
            ).fetchone()
            if not row:
                raise HTTPException(409, "批改任务已过期，请查看简答记录。")
            payload = json.loads(row[0])
            for x in payload["results"]:
                if x["id"] not in comments:
                    continue
                x.update(
                    comment=comments[x["id"]],
                    judge="AI 辅助评阅",
                    reason="已批改 · 不计分",
                )
                c.execute(
                    "update attempts set detail=? where id=? and owner=?",
                    (dump(x), x["id"], uid),
                )
            grading_summary(payload, True, message)
            c.execute(
                "update papers set result=? where id=? and owner=?",
                (dump(payload), pid, uid),
            )
        return payload
    finally:
        with sql(True) as c:
            c.execute("delete from grading where pid=? and ticket=?", (pid, ticket))


@router.post("/api/v1/practice/{pid}/grade")
def supplement(request: Request, pid: str, p: dict):
    if p.get("consent") is not True:
        raise HTTPException(422, "补评前请确认发送简答题、作答和评分依据。")
    uid = request.state.uid
    aid = p.get("attemptId")
    with sql(True) as c:
        if pid == "history" and type(aid) is int:
            # Old saved attempts have no paperId. Resolve via their original submission.
            row = c.execute(
                """select id,result from papers where owner=? and result is not null
                and exists (select 1 from json_each(papers.result,'$.results') j
                where json_extract(j.value,'$.id')=?)""",
                (uid, aid),
            ).fetchone()
        else:
            row = c.execute(
                "select id,result from papers where id=? and owner=?", (pid, uid)
            ).fetchone()
        if not row or not row["result"]:
            raise HTTPException(404, "未找到已交答卷")
        pid = row["id"]
        payload = json.loads(row["result"])
        rows = [
            x
            for x in payload["results"]
            if x["kind"] == "简答"
            and (aid is None or (type(aid) is int and x["id"] == aid))
        ]
        if not rows:
            raise HTTPException(422, "未找到待评简答题")
        if all(x.get("comment") for x in rows):
            return payload
        ticket = reserve(c, pid)
    return grade_saved(uid, pid, ticket, rows)


@router.post("/api/v1/review/{aid}/flag")
def flag(request: Request, aid: int, p: dict):
    """Quarantine a disputed attempt, without changing the immutable original reward."""
    uid = request.state.uid
    reason = str(p.get("reason", "")).strip()[:160]
    if not reason:
        raise HTTPException(422, "请简述题目问题")
    with sql(True) as c:
        row = c.execute(
            "select detail from attempts where id=? and owner=?", (aid, uid)
        ).fetchone()
        if not row:
            raise HTTPException(404, "没有找到这条作答")
        x = json.loads(row[0])
        pid = x.get("paperId")
        row = c.execute(
            "select result from papers where id=? and owner=?", (pid, uid)
        ).fetchone()
        if not row or not row[0] or x["kind"] == "简答":
            raise HTTPException(422, "仅支持本版已交卷的客观题")
        data = json.loads(row[0])
        if x.get("disputed") or x.get("reviewed"):
            return data
        x.update(
            id=aid,
            disputed=True,
            originalCorrect=x["correct"],
            correct=None,
            reason="已反馈 · 暂不计分",
            judge="待复核",
        )
        update_disputed(c, x, data)
        db = read(c)
        db["reports"].append(
            dict(
                id=secrets.token_hex(10),
                by=uid,
                type="question",
                target=str(aid),
                reason=reason,
                time=date.today().isoformat(),
                handled=False,
            )
        )
        write(c, db)
    return data


def resolve_dispute(c, db, actor, report_id, decision, reason):
    if decision not in ("void", "restore") or not reason.strip():
        raise HTTPException(422, "请选择作废或恢复并填写原因")
    report = next(
        (
            r
            for r in db["reports"]
            if r["id"] == report_id and r["type"] == "question" and not r["handled"]
        ),
        None,
    )
    if not report:
        raise HTTPException(409, "反馈已处理或不存在")
    aid = int(report["target"])
    uid = report["by"]
    row = c.execute(
        "select detail from attempts where owner=? and id=?", (uid, aid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "作答记录不存在")
    x = json.loads(row[0])
    pid = x["paperId"]
    data = json.loads(
        c.execute(
            "select result from papers where owner=? and id=?", (uid, pid)
        ).fetchone()[0]
    )
    restore = decision == "restore"
    x.update(
        correct=x["originalCorrect"] if restore else None,
        disputed=not restore,
        reviewed=True,
        judge="人工复核",
        reason=("已恢复原判" if restore else "题目作废 · 不计分") + "：" + reason[:120],
    )
    update_disputed(c, x, data)
    report.update(handled=True, decision=decision)
    db.setdefault("audit", []).append(
        dict(
            id=secrets.token_hex(10),
            actor=actor,
            target="题目 " + str(aid),
            before="pending",
            after=decision,
            reason=reason[:200],
            time=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
    )
    write(c, db)


def update_disputed(c, x, data):
    aid = x["id"]
    pid = x["paperId"]
    c.execute(
        "update attempts set correct=?,detail=? where id=?",
        (x["correct"], dump(x), aid),
    )
    data["results"] = [x if r["id"] == aid else r for r in data["results"]]
    data["valid"] = sum(r["correct"] is not None for r in data["results"])
    data["right"] = sum(r["correct"] is True for r in data["results"])
    c.execute("update papers set result=? where id=?", (dump(data), pid))
