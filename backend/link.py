"""One local read grant per user; the raw credential is only shown when issued."""

import json
import secrets
import time

from fastapi import APIRouter, HTTPException, Request

from .learning import brief, fetch
from .practice import history, spectrum
from .storage import digest, dump, read, sql
from .tools import TOOLS

router = APIRouter()


@router.post("/api/v1/link/grant")
def grant(request: Request, p: dict):
    uid = request.state.uid
    ids = p.get("ids")
    if not isinstance(ids, list) or not 1 <= len(ids) <= 30:
        raise HTTPException(422, "请选择授权资料")
    for mid in ids:
        fetch(uid, mid)
    key = secrets.token_urlsafe(40)
    with sql(True) as c:
        c.execute("delete from grants where uid=?", (uid,))
        c.execute(
            "insert into grants values(?,?,?,?)",
            (digest(key), uid, dump(ids), time.time() + 86400),
        )
    return {"token": key}


@router.post("/api/v1/link/revoke")
def revoke(request: Request):
    with sql(True) as c:
        c.execute("delete from grants where uid=?", (request.state.uid,))
    return {"ok": True}


@router.post("/api/v1/link/read")
def link_read(request: Request, p: dict):
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    name = p.get("name")
    a = p.get("arguments") or {}
    if name not in TOOLS or not isinstance(a, dict):
        raise HTTPException(422, "不支持的只读工具")
    with sql() as c:
        g = c.execute(
            "select * from grants where hash=? and expires>?",
            (digest(token), time.time()),
        ).fetchone()
        if not g:
            raise HTTPException(401, "请重新授权")
        scope = json.loads(g["scope"])
        uid = g["uid"]
        mid = a.get("id")
        if mid is not None and mid not in scope:
            raise HTTPException(403, "不在授权范围")
        if name == "search_notes":
            return [
                brief(d)
                for d in (fetch(uid, x) for x in scope)
                if str(a.get("query", "")) in d["title"]
            ]
        if name == "get_daily_tasks":
            nids = {
                x[0]
                for x in c.execute(
                    "select note,doc from deliveries where uid=?", (uid,)
                )
                if x[1] in scope
            }
            nids.update(x[5:] for x in scope if x.startswith("note-"))
            return [
                x for x in tasks_for(c, uid) if x["mid"] in scope and not x["done"]
            ] + [
                dict(title=x["noteTitle"], deadline=x["deadline"])
                for x in read(c)["plans"]
                if x["uid"] == uid and x["noteId"] in nids and x["status"] == "active"
            ]
        if not mid:
            raise HTTPException(422, "请选择资料")
        d = fetch(uid, mid)
        if name == "get_note":
            return dict(brief(d), summary=d["summary"], sources=d["sources"])
        if name == "get_source_excerpt":
            return [x for x in d["sources"] if x["id"] == a.get("source")]
        if name == "get_knowledge_points":
            return d["points"]
        if name == "get_wrong_questions":
            return [x for x in history(c, uid, mid) if x["correct"] is False]
        return [
            x
            for x in spectrum(c, uid, d)
            if name == "get_learning_progress" or x["state"] == "待复习"
        ]


def tasks_for(c, uid):
    return [
        dict(x)
        for x in c.execute(
            "select id,mid,day,title,done from tasks where owner=? order by day,id",
            (uid,),
        )
    ]


@router.get("/api/v1/tasks")
def tasks(request: Request):
    with sql() as c:
        return tasks_for(c, request.state.uid)


@router.post("/api/v1/tasks")
def schedule(request: Request, p: dict):
    from datetime import date, timedelta

    uid = request.state.uid
    mid = p.get("mid", "demo")
    fetch(uid, mid)
    lines = p.get("lines")
    if (
        not isinstance(lines, list)
        or not 1 <= len(lines) <= 7
        or not all(isinstance(x, str) and 0 < len(x.strip()) <= 200 for x in lines)
    ):
        raise HTTPException(422, "请按每天一行填写 1–7 天任务，每行不超过 200 字")
    with sql(True) as c:
        for i, title in enumerate(lines):
            c.execute(
                "insert into tasks(owner,mid,day,title) values(?,?,?,?)",
                (uid, mid, (date.today() + timedelta(days=i)).isoformat(), title),
            )
    return {"ok": True}


@router.post("/api/v1/tasks/{tid}")
def mark(request: Request, tid: int):
    with sql(True) as c:
        if not c.execute(
            "update tasks set done=1 where id=? and owner=?", (tid, request.state.uid)
        ).rowcount:
            raise HTTPException(404, "任务不存在")
    return {"ok": True}


@router.post("/api/v1/plan-draft")
def plan_draft(request: Request, p: dict):
    from datetime import date

    from .provider import ask, notice

    uid = request.state.uid
    d = fetch(uid, p.get("mid", "demo"))
    try:
        deadline = date.fromisoformat(p["exam"])
        days = min(7, (deadline - date.today()).days)
        minutes = p["minutes"]
        if days < 1 or type(minutes) is not int or not 5 <= minutes <= 180:
            raise ValueError()
    except (TypeError, ValueError, KeyError):
        raise HTTPException(422, "请填写未来的考试日期和每天 5–180 分钟的学习时间")
    with sql() as c:
        points = spectrum(c, uid, d)
    if not points:
        raise HTTPException(422, "请先为这份资料建立知识点")
    points.sort(
        key=lambda k: (
            k["state"] != "待复习",
            not k["total"],
            k["right"] / max(1, k["total"]),
        )
    )
    focus = [
        {key: k[key] for key in ("name", "total", "right", "state")}
        for k in points[:10]
    ]
    goal = str(p.get("goal", ""))[:160]
    obj = ask(
        '设计考前复习任务。输出 JSON {"lines":["任务"]}。给出指定天数，每天一条，单条不超过90字。每条写出一个所给知识点原名、具体动作和完成标准，不写日期或时长。不编造学习成绩。',
        dump(dict(days=days, minutes=minutes, goal=goal, exam=p["exam"], points=focus)),
        p.get("consent") is True,
        1200,
    )
    lines = obj.get("lines") if isinstance(obj, dict) else None
    ok = (
        isinstance(lines, list)
        and len(lines) == days
        and all(
            isinstance(s, str)
            and 3 < len(s) <= 90
            and "\n" not in s
            and any(k["name"] in s for k in focus)
            for s in lines
        )
        and len(set(lines)) == days
    )
    if not ok:
        actions = [
            "对照原文写出一个适用条件",
            "独立做一道题，写出理由",
            "换一个条件再试，比较两次结果",
            "回看错题，写出容易忽略的一步",
            "不看笔记复述核心结论",
            "用反例检验一个判断",
            "复盘一处错误并独立重做",
        ]
        lines = [
            focus[i % len(focus)]["name"] + " · " + actions[i] for i in range(days)
        ]
    return dict(
        engine="DeepSeek" if ok else "本地计划",
        notice="" if ok else notice("模型草稿不符合计划要求，已按实际练习记录安排。"),
        lines=[f"{minutes} 分钟 · {s}" for s in lines],
    )
