"""One local read grant per user; the raw credential is only shown when issued."""

import secrets, time, json
from fastapi import APIRouter, Request, HTTPException
from .storage import sql, digest, dump, read
from .learning import fetch, brief
from .practice import history, spectrum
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
        or len(lines) != 7
        or not all(isinstance(x, str) and 0 < len(x.strip()) <= 200 for x in lines)
    ):
        raise HTTPException(422, "请按每天一行填写七天任务，每行不超过 200 字")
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
