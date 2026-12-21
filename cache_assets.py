"""Refresh source hashes after frontend edits; keep static resources local."""

from hashlib import sha256
from pathlib import Path
import re

root = Path(__file__).resolve().parent / "frontend"


def rewrite(match):
    name = match[1]
    target = root / name
    if not target.is_file():
        raise ValueError(name)
    # Hash the LF representation stored by Git and shipped to Linux.
    content = target.read_bytes().replace(b"\r\n", b"\n")
    return "/assets/" + name + "?v=" + sha256(content).hexdigest()[:10]


for p in [*root.glob("js/*.js"), root / "index.html"]:
    raw = p.read_text("utf8")
    new = re.sub(r"/assets/([\w/-]+\.(?:js|css|svg))(?:\?v=\w+)?", rewrite, raw)
    if new != raw:
        p.write_bytes(new.encode())
