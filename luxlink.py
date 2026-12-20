"""Local stdio only. Does not import app, storage or provider."""

import os, sys, json, urllib.request
from backend.tools import TOOLS


def schema(name):
    fields = (
        []
        if name == "get_daily_tasks"
        else ["query"]
        if name == "search_notes"
        else ["id", "source"]
        if name == "get_source_excerpt"
        else ["id"]
    )
    return {
        "name": name,
        "description": TOOLS[name],
        "inputSchema": {
            "type": "object",
            "properties": {k: {"type": "string"} for k in fields},
            "required": [k for k in fields if k != "query"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def run(method, p):
    if method == "initialize":
        return dict(
            protocolVersion=p.get("protocolVersion", "2025-11-25")
            if p.get("protocolVersion")
            in ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
            else "2025-11-25",
            capabilities={"tools": {"listChanged": False}},
            serverInfo={"name": "LuxLink", "version": "0.5.0"},
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [schema(n) for n in TOOLS]}
    if method != "tools/call" or p["name"] not in TOOLS:
        raise ValueError()
    port = int(os.getenv("LUX_PORT", "3000"))
    key = os.environ["LUX_LINK_TOKEN"]
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/v1/link/read",
        json.dumps(p).encode(),
        {"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        ).open(req, timeout=8) as r:
            text = r.read().decode()
        return {"content": [{"type": "text", "text": text}]}
    except OSError:
        return {
            "isError": True,
            "content": [
                {"type": "text", "text": "请检查本地服务、凭据有效期与资料授权范围"}
            ],
        }


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        msg = {}
        try:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            result = {"result": run(msg["method"], msg.get("params", {}))}
        except Exception:
            result = {
                "error": {"code": -32602, "message": "检查工具名称、参数和本地配置"}
            }
        print(json.dumps(dict(jsonrpc="2.0", id=msg.get("id"), **result)), flush=True)
