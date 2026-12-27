"""Marketplace lifecycle: no model has permission to change listing state."""

import os
import re
import time
import uuid

from fastapi import HTTPException

from . import provider


def listed(note):
    return note.get("reviewState", "live") == "live" and not (
        note.get("medium") == "paper" and note.get("sold")
    )


def screen(note, consent):
    text = "\n".join(str(note[k]) for k in ("title", "subject", "grade", "content"))
    reason = ""
    if re.search(
        r"二维码|扫码|私下转账|站外付款|收款码|https?://|www\.", text, re.IGNORECASE
    ):
        reason = "外部链接或站外交易提示"
    if note["images"] and os.getenv("LUX_REVIEW_IMAGES") == "1":
        reason = "图片需人工核对"
    if os.getenv("LUX_REVIEW_AI") == "1":
        if not consent:
            reason = reason or "未授权 AI，改由人工核对"
        else:
            result = provider.ask(
                '仅对公开商品描述做风险初筛。识别诈骗、引流、违规交易、侵权、隐私泄露或不适宜公开内容。输出 {"risk":"pass 或 review","reason":"简要原因","evidence":"原文短句"}。不确定请选 review。',
                text,
                True,
                400,
            )
            if result.get("risk") != "pass":
                evidence = result.get("evidence")
                reason = "转人工：" + (
                    str(result.get("reason", ""))[:80] + " · " + evidence[:50]
                    if isinstance(evidence, str) and evidence and evidence in text
                    else "模型未提供可核对的通过结果"
                )
    if not reason:
        return
    note["reviewState"] = "pending"
    return dict(
        id=uuid.uuid4().hex[:12],
        type="note",
        by="screen",
        target=note["id"],
        reason=reason,
        time=time.strftime("%Y-%m-%d %H:%M"),
        handled=False,
    )


def moderate(db, uid, nid, state, reason):
    note = next((n for n in db["notes"] if n["id"] == nid), None)
    if not note:
        raise HTTPException(404, "找不到笔记")
    if state not in ("live", "hidden") or not reason.strip():
        raise HTTPException(422, "请确认处理方式并填写原因")
    before = note.get("reviewState", "live")
    note["reviewState"] = state
    db.setdefault("audit", []).append(
        dict(
            id=uuid.uuid4().hex,
            actor=uid,
            target=nid,
            before=before,
            after=state,
            reason=reason.strip()[:200],
            time=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
    )
    for r in db["reports"]:
        if r["target"] == nid and r["type"] == "note":
            r["handled"] = True
    for t in db["transactions"]:
        if state == "hidden" and t["noteId"] == nid and t["status"] == "pending":
            t.update(status="cancelled", doneTime=time.strftime("%Y-%m-%d %H:%M"))


def expire(db):
    now = time.time()
    for t in db["transactions"]:
        if t.get("expiresAt", now + 1) <= now and t["status"] == "pending":
            t.update(status="cancelled", doneTime=time.strftime("%Y-%m-%d %H:%M"))
