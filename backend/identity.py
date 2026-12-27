"""Session ownership is checked before both the old and the versioned endpoints."""

import time, secrets, os
from urllib.parse import urlsplit
from fastapi import Request, Response, HTTPException
from .storage import sql, digest

PUBLIC = {
    "/api/auth/register",
    "/api/auth/pwd",
    "/api/auth/reset",
    "/api/auth/logout",
    "/api/v1/session",
    "/api/v1/link/read",
    "/api/shop/goods",
    "/api/hot-notes",
    "/api/notes/{note_id}/view",
    "/api/v1/ai/status",
    "/api/ai/status",
    "/api/ai/settings",
}


def cookie_name():
    # Cookies share a host across ports; demo data stores must not share a login.
    return os.getenv("LUX_SESSION_COOKIE", "lux_session")


def issue(response, uid, remember=True):
    token = secrets.token_urlsafe(36)
    with sql(True) as c:
        c.execute("delete from sessions where expires<?", (time.time(),))
        c.execute(
            "insert into sessions values(?,?,?)",
            (digest(token), uid, time.time() + 86400 * 7),
        )
    response.set_cookie(
        cookie_name(),
        token,
        max_age=604800 if remember else None,
        httponly=True,
        samesite="lax",
        secure=os.getenv("LUX_HTTPS") == "1",
    )


def signout(request: Request, response: Response):
    with sql(True) as c:
        c.execute(
            "delete from sessions where hash=?",
            (digest(request.cookies.get(cookie_name(), "")),),
        )
    response.delete_cookie(cookie_name())
    return {"ok": True}


async def identify(request: Request):
    path = request.scope["route"].path
    if not path.startswith("/api/") and path != "/up/{name}":
        return
    origin = request.headers.get("origin")
    if (
        request.method != "GET"
        and origin
        and urlsplit(origin).netloc != request.headers["host"]
    ):
        raise HTTPException(403, "请使用本站提交")
    token = request.cookies.get(cookie_name(), "")
    uid = ""
    if token:
        with sql() as c:
            row = c.execute(
                "select uid from sessions where hash=? and expires>?",
                (digest(token), time.time()),
            ).fetchone()
            if row:
                uid = row[0]
    request.state.uid = uid
    if path in PUBLIC or path == "/up/{name}":
        return
    if request.method == "GET" and path in (
        "/api/notes",
        "/api/groups",
        "/api/groups/{gid}/notes",
    ):
        if (
            not request.query_params.get("uid")
            or request.query_params.get("uid") == uid
        ):
            return
        if path == "/api/groups" and request.query_params["uid"].startswith("u"):
            return
    if not uid:
        raise HTTPException(401, "请登录后继续")
    if path == "/api/auth/merge":
        raise HTTPException(403, "历史账号请通过离线迁移工具导入")
    for args in (request.path_params, request.query_params):
        if "uid" in args and args["uid"] != uid:
            raise HTTPException(403, "请使用自己的账号")
    if path.startswith("/api/v1/"):
        return
    if (
        request.method == "POST"
        and path != "/api/upload"
        and "uid" not in request.path_params
    ):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "请提交 JSON")
        body = await request.json()
        if not isinstance(body, dict) or body.get("uid") != uid:
            raise HTTPException(403, "请使用当前账号")
