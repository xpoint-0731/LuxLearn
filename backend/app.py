# -*- coding: utf-8 -*-
"""
校园笔记集市 · 云端联机版后端
所有人共用一份云端数据：发布互相可见、交易互通、互换跨用户流转。
支付为「模拟支付」：不产生真实扣款，但订单、余额、抽成真实记录在云端。
保留钱包与抽成体系，便于后续无缝接入真实微信支付。
"""
import json
import os
import time
import random
import uuid
import hashlib
from datetime import date as _date, datetime as _dts, timedelta as _td
from fastapi import FastAPI, Body, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from html import escape as html_escape
from fastapi.staticfiles import StaticFiles
from .market_rules import listed, screen, moderate, expire
from .config import BASE_DIR, FRONTEND_DIR, UPLOAD_DIR
from .storage import load_db, save_db
from .quiz_rules import has_evidence, scalar, study_lines
from .study_light import record_quiz_day, study_light
import urllib.request
try:
    from . import ai_guard as _guard   # 工程护栏：安全前置 / 复读检测 / 概念骨架 / 格式归一
except Exception:
    _guard = None

FEE_RATE = 0.04  # 平台抽成比例

# ---------- 知光学习助手（兼容旧接口） ----------

CAMPUS_AI_SYS = (
    "你是「校园笔记集市」的专属学习教练「小笔」，一个教育专项AI，只做四件事：\n"
    "1）督学：给拖延、不自律的学生制定学习计划并督促执行，语气像一位严格但暖心的学长，该批评就批评；\n"
    "2）导学：讲解大学各学科的学习方法、知识点和备考策略；\n"
    "3）教笔记：教学生用康奈尔笔记法、费曼学习法等方法记出好笔记；\n"
    "4）评估：帮人判断一份笔记值不值得获取、怎样用它学得最高效。\n"
    "规则：遇到与学习无关的问题（游戏、八卦、闲聊等）礼貌拒绝并把话题引回学习；"
    "坚决拒绝代写作业、代写论文、考试作弊等违反学术诚信的请求。"
    "回答口语化、简洁分点，像微信里说话，一次不超过6条。"
)
PLAN_DAYS = 7    # 学习计划周期（天）
PLAN_GOAL = 3    # 完成计划所需的通过打卡次数

# ---------- 真实账号体系：手机号 + 短信验证码 ----------
# 备案已通过，可接真账号。短信用腾讯云（服务器同云，内网最快）。
# 在服务器 systemd 环境变量里配上这 5 项即发真短信；不配则走开发模式（验证码进日志，便于联调）。
SMS_SECRET_ID = os.environ.get("SMS_SECRET_ID", "")      # 腾讯云 API SecretId
SMS_SECRET_KEY = os.environ.get("SMS_SECRET_KEY", "")    # 腾讯云 API SecretKey
SMS_SDK_APP_ID = os.environ.get("SMS_SDK_APP_ID", "")    # 短信应用 ID（SDKAppID）
SMS_SIGN = os.environ.get("SMS_SIGN", "")                # 短信签名，需与签名内容一致，如「校园笔记集市」
SMS_TEMPLATE_ID = os.environ.get("SMS_TEMPLATE_ID", "")  # 验证码短信模板 ID，模板含 {1}验证码 {2}有效分钟
SMS_REGION = os.environ.get("SMS_REGION", "ap-guangzhou")

def _sms_configured():
    return all([SMS_SECRET_ID, SMS_SECRET_KEY, SMS_SDK_APP_ID, SMS_SIGN, SMS_TEMPLATE_ID])

def _tc3_headers(secret_id, secret_key, service, host, action, version, region, payload):
    """腾讯云 API v3（TC3-HMAC-SHA256）签名，零依赖实现。"""
    import hashlib, hmac
    from datetime import datetime, timezone
    algorithm = "TC3-HMAC-SHA256"
    timestamp = int(time.time())
    date = datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")
    ct = "application/json; charset=utf-8"
    signed_headers = "content-type;host"
    hashed_payload = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    canonical_request = ("POST\n/\n\ncontent-type:%s\nhost:%s\n%s\n%s"
                         % (ct, host, signed_headers, hashed_payload))
    credential_scope = "%s/%s/tc3_request" % (date, service)
    string_to_sign = ("%s\n%s\n%s\n%s"
                      % (algorithm, timestamp, credential_scope,
                         hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()))
    def _hmac(key, msg):
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()
    secret_date = _hmac(("TC3" + secret_key).encode("utf-8"), date)
    secret_service = _hmac(secret_date, service)
    secret_signing = _hmac(secret_service, "tc3_request")
    signature = hmac.new(secret_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    authorization = ("%s Credential=%s/%s, SignedHeaders=%s, Signature=%s"
                     % (algorithm, secret_id, credential_scope, signed_headers, signature))
    return {"Authorization": authorization, "Content-Type": ct,
            "X-TC-Action": action, "X-TC-Timestamp": str(timestamp),
            "X-TC-Version": version, "X-TC-Region": region}

def _send_sms(phone, code):
    """发送登录验证码。返回 (ok, info)。未配置短信参数 → 开发模式：只打日志不发短信。"""
    if not _sms_configured():
        masked = phone[:3] + "****" + phone[-4:]
        print("[SMS-DEV] %s 的登录验证码是 %s（未配置短信参数，仅开发模式，配置后走真实短信）" % (masked, code), flush=True)
        return True, "dev"
    try:
        payload = json.dumps({
            "SmsSdkAppId": SMS_SDK_APP_ID, "SignName": SMS_SIGN,
            "TemplateId": SMS_TEMPLATE_ID,
            "TemplateParamSet": [code, "5"], "PhoneNumberSet": ["+86" + phone]})
        headers = _tc3_headers(SMS_SECRET_ID, SMS_SECRET_KEY, "sms",
                               "sms.tencentcloudapi.com", "SendSms", "2021-01-11",
                               SMS_REGION, payload)
        req = urllib.request.Request("https://sms.tencentcloudapi.com",
                                     data=payload.encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.loads(r.read().decode("utf-8"))
        err = d.get("Response", {}).get("Error")
        if err:
            print("短信发送失败:", err, flush=True)
            return False, err.get("Message", "短信服务返回错误")
        return True, "sent"
    except Exception as e:
        print("短信发送异常:", e, flush=True)
        return False, str(e)


def _load_sms_conf():
    """优先读环境变量；缺失项从 BASE_DIR/sms.conf 读（KEY=VALUE 每行一项）。
    这样配短信不用改 systemd、不用编辑器，写个文件重启即可。"""
    global SMS_SECRET_ID, SMS_SECRET_KEY, SMS_SDK_APP_ID, SMS_SIGN, SMS_TEMPLATE_ID
    conf = os.path.join(BASE_DIR, "sms.conf")
    vals = {}
    try:
        with open(conf, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        return
    SMS_SECRET_ID = SMS_SECRET_ID or vals.get("SMS_SECRET_ID", "")
    SMS_SECRET_KEY = SMS_SECRET_KEY or vals.get("SMS_SECRET_KEY", "")
    SMS_SDK_APP_ID = SMS_SDK_APP_ID or vals.get("SMS_SDK_APP_ID", "")
    SMS_SIGN = SMS_SIGN or vals.get("SMS_SIGN", "")
    SMS_TEMPLATE_ID = SMS_TEMPLATE_ID or vals.get("SMS_TEMPLATE_ID", "")
    try:
        os.chmod(conf, 0o600)
    except Exception:
        pass
    if _sms_configured():
        print("[SMS] 已加载短信配置（sms.conf），真实短信模式已启用", flush=True)
    else:
        print("[SMS] sms.conf 存在但配置不完整，仍是开发模式", flush=True)


_load_sms_conf()
OWNER_UID = os.getenv("LUX_ADMIN_UID", "").strip() or None  # 平台管理员身份（可在「我的」进入管理后台）

# 内容安全：敏感词过滤（覆盖黄赌毒、诈骗、灰产、代写等高风险词）
SENSITIVE_WORDS = [
    "约炮", "裸聊", "成人影片", "黄片", "色情", "性服务", "包小姐", "一夜情",
    "赌博", "博彩", "赌球", "私彩", "时时彩", "网赌",
    "刷单", "刷信誉", "代刷", "刷钻", "套路贷", "无抵押贷款", "贷款诈骗",
    "办证", "刻章", "刻章办证", "枪手", "代写论文", "出售答案", "代考",
    "出售个人信息", "出售数据", "办假证", "迷药", "违禁",
]



def _today():
    return time.strftime("%Y-%m-%d", time.localtime())


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def _uid():
    return uuid.uuid4().hex[:12]


def _safe(text):
    """内容安全：命中敏感词返回原因，否则返回 None。"""
    if not text:
        return None
    t = text.lower()
    for w in SENSITIVE_WORDS:
        if w in t:
            return "内容包含不被允许的词汇「%s」" % w
    return None


def _heat(n):
    """笔记热度：浏览量 + 成交量×5（成交更能说明价值）。"""
    return int(n.get("views", 0) or 0) + int(n.get("sold", 0) or 0) * 5


def _heat_text(h):
    if h >= 10000:
        return "%.1fW" % (h / 10000.0)
    if h >= 1000:
        return "%.1fK" % (h / 1000.0)
    return str(h)


def get_user(db, uid, nick=None):
    u = db["users"].get(uid)
    if not u:
        u = {"nickName": nick or ("同学" + uid[:4].upper()),
             "balance": 0.0, "points": 20, "owned": [], "withdraws": [], "blocked": []}
        db["users"][uid] = u
    else:
        # 兼容旧数据
        u.setdefault("balance", 0.0)
        u.setdefault("withdraws", [])
        u.setdefault("points", 20)
        u.setdefault("owned", [])
        u.setdefault("blocked", [])
        if nick and u["nickName"] != nick:
            u["nickName"] = nick
    return u


from fastapi import Depends, Response, Request, HTTPException
from . import storage, identity, provider
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    storage.init()
    yield

app = FastAPI(title="知光 LuxLearn",version="0.6.1",dependencies=[Depends(identity.identify)],lifespan=lifespan)
app.post('/api/auth/logout')(identity.signout)

@app.get('/api/v1/session')
def current(request:Request):
    uid=request.state.uid
    return {'uid':uid,'nickName':load_db()['users'].get(uid,{}).get('nickName','') if uid else ''}

app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")


@app.get("/")
def index():
    icp = os.getenv("LUX_ICP", "").strip()
    if icp:
        page = (FRONTEND_DIR / "index.html").read_text("utf8")
        link = f'<a href="https://beian.miit.gov.cn/" rel="noopener" target="_blank">{html_escape(icp)}</a>'
        return HTMLResponse(page.replace('<span>知光 LuxLearn · 模拟交易</span>', link), headers={"Cache-Control": "no-store"})
    # no-cache：保证更新后用户刷新即可看见新版本
    return FileResponse(
        FRONTEND_DIR / "index.html",
        headers={"Cache-Control": "no-store, must-revalidate"},
    )


@app.get("/dl/{fname}")
def download(fname: str):
    allow = ("notes-app.tar.gz", "deploy.sh", "deploy.txt", "notes.dat", "update.txt", "update.dat", "fix.txt",
             # 知光学习助手 部署包（模型/推理程序/一键脚本/指南）
             "campus-edu-ai.gguf", "llama-bin.tar.gz", "ai-setup.txt", "ai-check.txt", "ai-fix.txt", "ai-pull.txt",
             "ai-model.txt", "README.txt")
    if fname not in allow:
        return JSONResponse({"ok": False}, status_code=404)
    return FileResponse(os.path.join(BASE_DIR, fname))


# ---------- 笔记 ----------
NOTE_TRACKS = ("undergrad", "postgrad", "civil")


def _note_track(note):
    """优先用发布时的分类；旧笔记从标题、科目和年级判断。"""
    track = note.get("track")
    if track in NOTE_TRACKS:
        return track
    grade = note.get("grade") or ""
    label = " ".join(str(note.get(key) or "") for key in ("title", "subject", "grade"))
    if any(word in label for word in ("考公", "公务员考试", "国考", "省考", "行测", "申论")):
        return "civil"
    if any(word in label for word in ("考研", "研究生考试")):
        return "postgrad"
    if grade in ("大一", "大二", "大三", "大四", "本科"):
        return "undergrad"
    return ""


@app.get("/api/notes")
def list_notes(kw: str = "", filter: str = "all", uid: str = "",
               sort: str = "latest", subject: str = "", featured: str = "",
               grade: str = "", track: str = ""):
    db = load_db()
    out = []
    for n in db["notes"]:
        if not listed(n):continue
        if filter in ('paper','digital') and n.get('medium','digital')!=filter:continue
        if filter == "sell" and n["type"] != "sell":
            continue
        if filter == "swap" and n["type"] != "swap":
            continue
        if filter == "mine" and n.get("authorUid") != uid:
            continue
        if kw and kw not in (n["title"] + n["content"] + n["subject"] + n["grade"]):
            continue
        if grade and n.get("grade") != grade:
            continue
        if track and _note_track(n) != track:
            continue
        # 学科筛选（分类标签栏）：考研类单独归入「考研」标签
        if subject:
            subj = n.get("subject", "")
            if subject == "考研":
                if "考研" not in (n["title"] + n["content"] + subj + n.get("grade", "")):
                    continue
            elif subj != subject:
                continue
        # 本周精选：热度最高的笔记才入选
        if featured == "1" and _heat(n) < 20:
            continue
        out.append(n)
    # 排序：最新(默认) / 免费 / 高赞(热度) / 精选(热度)
    if sort == "free":
        out.sort(key=lambda n: (float(n.get("price", 0) or 0) > 0, -_heat(n)))
    elif sort in ("hot", "featured"):
        out.sort(key=lambda n: -_heat(n))
    # latest：保持 db 原顺序（新发布的 insert(0) 在前）
    return {"notes": out, "heat": {n["id"]: _heat_text(_heat(n)) for n in out}}


@app.get("/api/hot-notes")
def hot_notes(limit: int = 6):
    """24h 热门笔记榜：按热度排序的 Top N。"""
    db = load_db()
    arr = sorted((n for n in db["notes"] if listed(n)), key=lambda n: -_heat(n))[:max(1, min(limit, 20))]
    return {"notes": [{"id": n["id"], "title": n["title"], "subject": n.get("subject", ""),
                       "type": n.get("type", "sell"), "price": n.get("price", 0),
                       "image": (n.get("images") or [None])[0],
                       "heat": _heat_text(_heat(n)), "views": n.get("views", 0),
                       "sold": n.get("sold", 0)} for n in arr]}



@app.post("/api/notes")
def create_note(payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    if not uid:
        return JSONResponse({"error": "missing uid"}, status_code=400)
    user = get_user(db, uid, payload.get("nickName", ""))
    note_type = payload.get("type") if payload.get("type") in ("sell", "swap") else "sell"
    note = {
        "id": _uid(),
        "title": (payload.get("title") or "").strip(),
        "subject": payload.get("subject") or "其他",
        "grade": payload.get("grade") or "大一",
        "type": note_type,
        "price": round(float(payload.get("price") or 0), 2) if note_type == "sell" else 0,
        "author": user["nickName"],
        "authorUid": uid,
        "content": (payload.get("content") or "").strip(),
        "images": [x for x in (payload.get("images") or [])[:3]
                   if isinstance(x, str) and "/" not in x and ".." not in x][:3],
        "time": _today(),
        "views": 0,
        "sold": 0,
    }
    if payload.get("track") in NOTE_TRACKS:
        note["track"] = payload["track"]
    if not note["title"] or not note["content"]:
        return JSONResponse({"error": "标题和简介不能为空"}, status_code=400)
    material = payload.get("practiceText", "")
    if not isinstance(material, str) or len(material) > 8000:
        return JSONResponse({"error": "练习素材请填写不超过 8000 字的文字"}, status_code=400)
    material = material.strip()
    if material and not any(study_lines(material, _CONCEPT_KW)):
        return JSONResponse({"error": "请按示例填写一条定义、公式或带解答的例题，也可以留空发布。"}, status_code=400)
    bad = _safe(note["title"]) or _safe(note["content"]) or _safe(material)
    if bad:
        return JSONResponse({"error": bad}, status_code=400)
    if note_type == "sell" and not 0 < note["price"] <= 99999:
        return JSONResponse({"error": "售卖笔记需填写正确价格"}, status_code=400)
    # 独立保存，避免在市场列表、搜索和小组接口中公开练习素材。标记区分旧版混合文本。
    note["hasPractice"] = bool(material)
    if payload.get('materialId'):
        from .learning import package
        package(db,uid,note,payload)
    note['medium']='paper' if payload.get('medium')=='paper' else 'digital'
    if note['medium']=='paper' and (note_type!='sell' or material or note.get('package')):
        raise HTTPException(422,'纸质单件仅支持出售，请取消学习包并清空练习素材')
    # Do not hold a write lock during a paid request, or save a stale marketplace snapshot afterwards.
    report=screen(note,payload.get('reviewConsent') is True)
    pack=db.get('packages',{}).get(note['id'])
    with storage.sql(True) as c:
        current=storage.read(c)
        user=get_user(current,uid,payload.get('nickName',''))
        if report:current['reports'].append(report)
        if pack:current.setdefault('packages',{})[note['id']]=pack
        if material:current.setdefault('practiceTexts',{})[note['id']]=material
        current['notes'].insert(0,note)
        if listed(note):user['points']+=10
        storage.write(c,current)
    return {"ok": True, "note": note}


@app.post("/api/notes/{note_id}/delete")
def delete_note(note_id: str, payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    for i, n in enumerate(db["notes"]):
        if n["id"] == note_id:
            if n.get("authorUid") != uid:
                return JSONResponse({"error": "只有发布者能删除这条笔记"}, status_code=403)
            db.get("practiceTexts", {}).pop(note_id, None)
            db["notes"].pop(i)
            save_db(db)
            return {"ok": True}
    return JSONResponse({"error": "not found"}, status_code=404)


# ---------- 跨校备考小组 ----------
def _group_view(g, uid="", names=None):
    """把小组转成前端视图：成员数、打卡榜、当前用户是否已加入/今日是否打卡。"""
    names = names or {}
    members = g.get("members", [])
    checkins = g.get("checkins", {})
    board = sorted(((u, len(v)) for u, v in checkins.items() if v),
                   key=lambda kv: -kv[1])[:8]
    return {
        "id": g["id"], "name": g.get("name", ""), "subject": g.get("subject", ""),
        "desc": g.get("desc", ""), "createTime": g.get("createTime", ""),
        "memberCount": len(members),
        "joined": uid in members,
        "myDays": len(checkins.get(uid, [])),
        "checkedToday": _today() in checkins.get(uid, []),
        "board": [{"uid": u, "nick": names.get(u, "同学"), "days": d} for u, d in board],
    }


@app.get("/api/groups")
def list_groups(uid: str = ""):
    db = load_db()
    names = {u: v.get("nickName", "同学") for u, v in db["users"].items()}
    arr = [_group_view(g, uid, names) for g in db.get("groups", [])]
    arr.sort(key=lambda g: (-g["memberCount"], -g["board"][0]["days"] if g["board"] else 0))
    return {"groups": arr}


@app.post("/api/groups/{gid}/join")
def group_join(gid: str, payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    if not uid:
        return JSONResponse({"error": "missing uid"}, status_code=400)
    get_user(db, uid, payload.get("nickName", ""))
    for g in db.get("groups", []):
        if g["id"] == gid:
            if uid not in g.setdefault("members", []):
                g["members"].append(uid)
                save_db(db)
            return {"ok": True, "joined": True}
    return JSONResponse({"error": "小组不存在"}, status_code=404)


@app.post("/api/groups/{gid}/leave")
def group_leave(gid: str, payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    for g in db.get("groups", []):
        if g["id"] == gid:
            if uid in g.get("members", []):
                g["members"].remove(uid)
                save_db(db)
            return {"ok": True, "joined": False}
    return JSONResponse({"error": "小组不存在"}, status_code=404)


@app.post("/api/groups/{gid}/checkin")
def group_checkin(gid: str, payload: dict = Body(...)):
    """每日打卡：同一天重复打卡只提示，不重复加分。"""
    db = load_db()
    uid = payload.get("uid", "")
    if not uid:
        return JSONResponse({"error": "missing uid"}, status_code=400)
    user = get_user(db, uid, payload.get("nickName", ""))
    for g in db.get("groups", []):
        if g["id"] == gid:
            if uid not in g.get("members", []):
                return JSONResponse({"error": "先加入小组才能打卡"}, status_code=400)
            days = g.setdefault("checkins", {}).setdefault(uid, [])
            if _today() in days:
                return {"ok": True, "again": True, "days": len(days),
                        "msg": "今天已经打过卡啦，明天再来 💪"}
            days.append(_today())
            user["points"] = user.get("points", 0) + 5  # 打卡奖励积分
            save_db(db)
            return {"ok": True, "again": False, "days": len(days),
                    "points": user["points"], "msg": "打卡成功 +5 积分，连续保持！🔥"}
    return JSONResponse({"error": "小组不存在"}, status_code=404)


@app.get("/api/groups/{gid}/notes")
def group_notes(gid: str):
    """组内共享笔记：小组成员发布的笔记。"""
    db = load_db()
    g = next((x for x in db.get("groups", []) if x["id"] == gid), None)
    if not g:
        return JSONResponse({"error": "小组不存在"}, status_code=404)
    members = set(g.get("members", []))
    return {"notes": [n for n in db["notes"] if listed(n) and n.get("authorUid") in members]}


@app.post("/api/groups")
def create_group(payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    name = (payload.get("name") or "").strip()
    if not uid or not name:
        return JSONResponse({"error": "缺少 uid 或小组名"}, status_code=400)
    user = get_user(db, uid, payload.get("nickName", ""))
    bad = _safe(name)
    if bad:
        return JSONResponse({"error": bad}, status_code=400)
    g = {"id": "grp_" + _uid(), "name": name[:20],
         "subject": payload.get("subject") or "其他",
         "desc": (payload.get("desc") or "").strip()[:80],
         "members": [uid], "checkins": {}, "createdBy": uid, "createTime": _today()}
    db.setdefault("groups", []).insert(0, g)
    user["points"] = user.get("points", 0) + 10  # 建组奖励
    save_db(db)
    return {"ok": True, "group": g}


@app.post("/api/notes/{note_id}/view")
def view_note(note_id: str):
    with storage.sql(True) as c:
        db = storage.read(c)
        for n in db["notes"]:
            if n["id"] == note_id:
                n["views"] = n.get("views", 0) + 1
                storage.write(c,db)
                return {"ok": True, "views": n["views"]}
        return JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/notes/{note_id}/buy")
def buy_note(note_id: str, payload: dict = Body(...)):
    """下单：生成一笔「待支付」交易记录，暂不入账、不交付。
    仅当确认支付（/api/transactions/{tid}/pay）后才完成结算与交付。
    后续接入真实微信支付时，payment 步骤替换为微信支付+分账即可。"""
    with storage.sql(True) as c:
        db = storage.read(c)
        uid = payload.get("uid", "")
        if not uid:
            return JSONResponse({"error": "missing uid"}, status_code=400)
        expire(db)
        buyer = get_user(db, uid, payload.get("nickName", ""))
        for n in db["notes"]:
            if n["id"] == note_id:
                if not listed(n):raise HTTPException(409,'这份笔记暂不可购买')
                if n.get('medium')=='paper' and any(t['noteId']==note_id and t['status']=='pending' and t['aUid']!=uid for t in db['transactions']):
                    raise HTTPException(409,'该纸质笔记已被预订，未付款 15 分钟后释放')
                if n["type"] != "sell":
                    return JSONResponse({"error": "该笔记仅支持互换"}, status_code=400)
                if n["id"] in buyer["owned"]:
                    return JSONResponse({"error": "你已拥有这份笔记"}, status_code=400)
                if n.get("authorUid") == uid:
                    return JSONResponse({"error": "不能购买自己发布的笔记"}, status_code=400)
                # 已存在同笔待支付订单则直接复用，避免重复下单
                for t in db["transactions"]:
                    if (t.get("type") == "buy" and t.get("aUid") == uid
                            and t.get("noteId") == note_id and t.get("status") == "pending"):
                        return {"ok": True, "tid": t["id"], "reuse": True,
                                "amount": t["amount"], "fee": t["fee"], "income": t["income"]}
                fee = round(n["price"] * FEE_RATE, 2)
                income = round(n["price"] - fee, 2)
                seller = get_user(db, n.get("authorUid", ""))
                tx = {
                    "id": _uid(), "type": "buy",
                    "aUid": uid, "aNick": buyer["nickName"],
                    "bUid": n.get("authorUid", ""), "bNick": seller["nickName"],
                    "noteId": n["id"], "noteTitle": n["title"], "otherTitle": "",
                    "amount": n["price"], "fee": fee, "income": income,
                    "status": "pending", "createTime": _now(), "payTime": "", "doneTime": "",
                }
                if n.get('medium')=='paper':tx.update(medium='paper',expiresAt=time.time()+900)
                db["transactions"].append(tx)
                storage.write(c,db)
                return {"ok": True, "tid": tx["id"], "amount": n["price"], "fee": fee, "income": income}
        return JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/transactions/{tid}/pay")
def pay_transaction(tid: str, payload: dict = Body(...)):
    """确认支付（模拟）：完成结算——买家获得笔记、卖家余额入账（已扣平台抽成）、记录完成时间。"""
    with storage.sql(True) as c:
        db = storage.read(c)
        uid = payload.get("uid", "")
        for t in db["transactions"]:
            if t["id"] == tid:
                if t["type"] != "buy":
                    return JSONResponse({"error": "该交易类型不可支付"}, status_code=400)
                if t["aUid"] != uid:
                    return JSONResponse({"error": "只有买家本人可以支付"}, status_code=403)
                if t['status']=='completed':return {'ok':True,'reuse':True}
                expire(db)
                if t['status']!='pending':raise HTTPException(409,'订单已取消')
                buyer = get_user(db, t["aUid"])
                if t["noteId"] in buyer["owned"]:
                    t["status"] = "completed"; t["payTime"] = _now(); t["doneTime"] = t["payTime"]
                    storage.write(c,db)
                    return {"ok": True, "reuse": True}
                note = next((x for x in db["notes"] if x["id"] == t["noteId"]), None)
                if not note or not listed(note):
                    return JSONResponse({"error": "笔记不存在或已下架"}, status_code=404)
                seller = get_user(db, t["bUid"])
                buyer["owned"].append(t["noteId"])
                seller["balance"] = round(seller["balance"] + t["income"], 2)
                note["sold"] = note.get("sold", 0) + 1
                t["status"] = "completed"; t["payTime"] = _now(); t["doneTime"] = t["payTime"]
                storage.write(c,db)
                return {"ok": True, "income": t["income"], "fee": t["fee"]}
        return JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/transactions/{tid}/cancel")
def cancel_transaction(tid: str, payload: dict = Body(...)):
    """取消待支付订单：仅买家本人可取消，仅在 pending 状态有效。"""
    with storage.sql(True) as c:
        db = storage.read(c)
        uid = payload.get("uid", "")
        for t in db["transactions"]:
            if t["id"] == tid:
                if t["status"] != "pending":
                    return JSONResponse({"error": "该订单已支付或已取消，无法取消"}, status_code=400)
                if t["aUid"] != uid:
                    return JSONResponse({"error": "只有买家本人可以取消"}, status_code=403)
                t["status"] = "cancelled"; t["doneTime"] = _now()
                storage.write(c,db)
                return {"ok": True}
        return JSONResponse({"error": "not found"}, status_code=404)


# ---------- 我的 ----------
@app.get("/api/me/{uid}/study-light")
def get_study_light(uid: str):
    db = load_db()
    if not uid.startswith("p") or uid not in db.get("users", {}):
        return JSONResponse({"error": "请先登录"}, status_code=404)
    return study_light(db, uid, _date.today())


@app.get("/api/me/{uid}")
def get_me(uid: str, nick: str = ""):
    db = load_db()
    user = get_user(db, uid, nick or None)
    my_swaps = [s for s in db["swaps"] if s["fromUid"] == uid or s["toUid"] == uid]
    my_swaps.sort(key=lambda s: s.get("time", ""), reverse=True)
    expire(db)
    my_txs = [t for t in db["transactions"] if t.get("aUid") == uid or t.get("bUid") == uid]
    my_txs.sort(key=lambda t: t.get("createTime", ""), reverse=True)
    # 为每条交易标注当前用户的角色，便于前端展示「我是买家/卖家」
    for t in my_txs:
        if t["type"] == "buy":
            t["role"] = "buyer" if t.get("aUid") == uid else "seller"
            t["peer"] = t["bNick"] if t["role"] == "buyer" else t["aNick"]
        else:
            t["role"] = "initiator" if t.get("aUid") == uid else "receiver"
            t["peer"] = t["bNick"] if t["role"] == "initiator" else t["aNick"]
    my_plans = [p for p in db["plans"] if p.get("uid") == uid]
    my_plans.sort(key=lambda p: p.get("createTime", ""), reverse=True)
    _annotate_plans(my_plans)
    owned_set = set(user.get("owned", []))
    owned_notes = [{"id": n["id"], "title": n.get("title", ""),
                    "subject": n.get("subject", ""),
                    "hasPractice": False if n.get("package") else n["hasPractice"] if "hasPractice" in n else any(study_lines(n.get("content") or "", _CONCEPT_KW))}
                   for n in db["notes"] if n["id"] in owned_set or n.get("authorUid")==uid]
    weak = sorted(user.get("weakPoints", {}).items(),
                  key=lambda kv: (-kv[1]["wrong"], -kv[1]["total"]))
    return {
        "nickName": user["nickName"],
        "balance": user["balance"],
        "points": user["points"],
        "owned": user["owned"],
        "ownedNotes": owned_notes,
        "weakPoints": [{"kp": k, **v} for k, v in weak],
        "withdraws": user["withdraws"],
        "blocked": user.get("blocked", []),
        "swaps": my_swaps,
        "transactions": my_txs,
        "plans": my_plans,
        "feeRate": FEE_RATE, "admin": bool(OWNER_UID and uid==OWNER_UID), "reviewAI":os.getenv("LUX_REVIEW_AI")=="1",
    }


@app.post("/api/me/{uid}/nick")
def set_nick(uid: str, payload: dict = Body(...)):
    db = load_db()
    nick = (payload.get("nickName") or "").strip()
    if not nick:
        return JSONResponse({"error": "昵称不能为空"}, status_code=400)
    bad = _safe(nick)
    if bad:
        return JSONResponse({"error": bad}, status_code=400)
    user = get_user(db, uid)
    old = user["nickName"]
    user["nickName"] = nick
    for n in db["notes"]:
        if n.get("authorUid") == uid:
            n["author"] = nick
    save_db(db)
    return {"ok": True, "old": old, "nickName": nick}


@app.post("/api/me/{uid}/withdraw")
def withdraw(uid: str):
    """模拟提现：余额清零并生成记录。正式版对接微信支付企业付款/分账。"""
    db = load_db()
    user = get_user(db, uid)
    if user["balance"] <= 0:
        return JSONResponse({"error": "没有可提现余额"}, status_code=400)
    amount = user["balance"]
    user["withdraws"].insert(0, {"id": _uid(), "amount": amount, "time": _today()})
    user["balance"] = 0.0
    save_db(db)
    return {"ok": True, "amount": amount}


# ---------- 互换 ----------
@app.post("/api/swap")
def create_swap(payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    from_note = payload.get("fromNote", "")
    to_note = payload.get("toNote", "")
    notes = {n["id"]: n for n in db["notes"] if listed(n) and n.get("medium")!="paper"}
    if from_note not in notes or to_note not in notes:
        return JSONResponse({"error": "笔记不存在"}, status_code=404)
    fn, tn = notes[from_note], notes[to_note]
    if fn.get("authorUid") != uid:
        return JSONResponse({"error": "只能用自己的笔记发起互换"}, status_code=400)
    if tn.get("authorUid") == uid:
        return JSONResponse({"error": "不能和自己互换"}, status_code=400)
    for s in db["swaps"]:
        if (s["fromUid"] == uid and s["toNote"] == to_note
                and s["status"] == "pending"):
            return JSONResponse({"error": "你已发起过对该笔记的互换，等待对方处理"}, status_code=400)
    user = get_user(db, uid, payload.get("nickName", ""))
    swap = {
        "id": _uid(), "fromUid": uid, "fromNick": user["nickName"],
        "fromNote": from_note, "fromTitle": fn["title"],
        "toNote": to_note, "toTitle": tn["title"],
        "toUid": tn.get("authorUid", ""), "toAuthor": tn["author"],
        "status": "pending", "time": _today(),
    }
    db["swaps"].insert(0, swap)
    save_db(db)
    return {"ok": True, "swap": swap}


@app.post("/api/swap/{swap_id}/accept")
def accept_swap(swap_id: str, payload: dict = Body(...)):
    with storage.sql(True) as c:
        db = storage.read(c)
        uid = payload.get("uid", "")
        for s in db["swaps"]:
            if s["id"] == swap_id:
                if s["status"] != "pending":
                    return JSONResponse({"error": "该请求已处理"}, status_code=400)
                if s["toUid"] != uid:
                    return JSONResponse({"error": "只有笔记主人能接受互换"}, status_code=403)
                if not {s['toNote'],s['fromNote']} <= {n['id'] for n in db['notes'] if listed(n) and n.get('medium')!='paper'}:raise HTTPException(409,'笔记已下架')
                s["status"] = "done"
                a = get_user(db, s["fromUid"])
                b = get_user(db, s["toUid"])
                if s["toNote"] not in a["owned"]:
                    a["owned"].append(s["toNote"])
                if s["fromNote"] not in b["owned"]:
                    b["owned"].append(s["fromNote"])
                # 互换完成，写入交易记录（以物易物，无金额）
                tx = {
                    "id": _uid(), "type": "swap",
                    "aUid": s["fromUid"], "aNick": s["fromNick"],
                    "bUid": s["toUid"], "bNick": s["toAuthor"],
                    "noteId": s["fromNote"], "noteTitle": s["fromTitle"],
                    "otherTitle": s["toTitle"], "otherNoteId": s["toNote"],
                    "amount": 0.0, "fee": 0.0, "income": 0.0,
                    "status": "completed", "createTime": _now(), "payTime": _now(), "doneTime": _now(),
                }
                db["transactions"].append(tx)
                storage.write(c,db)
                return {"ok": True}
        return JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/swap/{swap_id}/reject")
def reject_swap(swap_id: str, payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    for s in db["swaps"]:
        if s["id"] == swap_id:
            if s["status"] != "pending":
                return JSONResponse({"error": "该请求已处理"}, status_code=400)
            if s["toUid"] != uid:
                return JSONResponse({"error": "只有笔记主人能拒绝互换"}, status_code=403)
            s["status"] = "rejected"
            save_db(db)
            return {"ok": True}
    return JSONResponse({"error": "not found"}, status_code=404)


# ---------- AI 督学：学习计划 ----------
def _annotate_plans(plans):
    """为学习计划附加进度、剩余天数、是否逾期等展示字段。"""
    td = _date.today()
    today = _today()
    for p in plans:
        passed = [c for c in p.get("checkins", []) if c.get("passed")]
        p["passedCount"] = len(passed)
        p["checkedToday"] = any(c.get("date") == today for c in p.get("checkins", []))
        try:
            p["daysLeft"] = (_dts.strptime(p["deadline"][:10], "%Y-%m-%d").date() - td).days
        except Exception:
            p["daysLeft"] = 0
        p["overdue"] = (p.get("status") == "active"
                        and p["daysLeft"] < 0 and p["passedCount"] < p.get("goal", PLAN_GOAL))


@app.post("/api/plan")
def create_plan(payload: dict = Body(...)):
    """为已获取的笔记制定学习计划：默认 7 天周期、3 次通过打卡完成。
    打卡内容由 AI 评阅督促（前端负责调用 AI，后端负责记录、积分与完成判定）。"""
    db = load_db()
    uid = payload.get("uid", "")
    note_id = payload.get("noteId", "")
    user = get_user(db, uid, payload.get("nickName", ""))
    note = next((n for n in db["notes"] if n["id"] == note_id), None)
    if not note:
        return JSONResponse({"error": "笔记不存在"}, status_code=404)
    for p in db["plans"]:
        if (p["uid"] == uid and p["noteId"] == note_id and p["status"] == "active"):
            return {"ok": True, "reuse": True, "plan": p}
    steps = [s for s in (payload.get("steps") or []) if isinstance(s, str) and s.strip()][:3]
    if not steps:
        steps = ["通读「%s」全文，划出重点与疑问" % note["title"],
                 "整理这份笔记的知识框架，写下 3 个核心要点",
                 "合上笔记凭记忆复述要点，再对照查漏补缺"]
    deadline = (_date.today() + _td(days=PLAN_DAYS)).strftime("%Y-%m-%d")
    plan = {
        "id": _uid(), "uid": uid, "nick": user["nickName"],
        "noteId": note_id, "noteTitle": note["title"],
        "subject": note.get("subject", ""),
        "steps": steps, "goal": PLAN_GOAL, "deadline": deadline,
        "checkins": [], "status": "active", "createTime": _now(),
    }
    db["plans"].append(plan)
    save_db(db)
    return {"ok": True, "plan": plan}


@app.get("/api/plans/{uid}")
def get_plans(uid: str):
    db = load_db()
    mine = [p for p in db["plans"] if p["uid"] == uid]
    mine.sort(key=lambda p: p.get("createTime", ""), reverse=True)
    _annotate_plans(mine)
    return {"plans": mine}


@app.post("/api/plan/{pid}/checkin")
def checkin_plan(pid: str, payload: dict = Body(...)):
    """每日打卡：提交学习成果（AI 评阅是否通过）。通过 +5 积分；累计达标则计划完成 +20 积分。
    未通过的提交不记录，学生可完善后当日重试，直到 AI 认可为止。"""
    db = load_db()
    uid = payload.get("uid", "")
    text = (payload.get("text") or "").strip()
    passed = bool(payload.get("passed"))
    for p in db["plans"]:
        if p["id"] == pid:
            if p["uid"] != uid:
                return JSONResponse({"error": "只能打卡自己的学习计划"}, status_code=403)
            if p["status"] != "active":
                return JSONResponse({"error": "该计划已完成，无需打卡"}, status_code=400)
            today = _today()
            if any(c.get("passed") and c.get("date") == today for c in p["checkins"]):
                return {"ok": True, "reuse": True, "msg": "今天已经打过卡了，明天再来"}
            if len(text) < 10:
                return JSONResponse({"error": "学习成果至少写 10 个字，认真一点"}, status_code=400)
            if not passed:
                # AI 判定未通过：不记录，督促其继续学习后重交
                return {"ok": True, "passed": False}
            p["checkins"].append({"date": today, "time": _now(), "text": text, "passed": True})
            user = get_user(db, uid)
            user["points"] += 5
            done = False
            if len([c for c in p["checkins"] if c.get("passed")]) >= p.get("goal", PLAN_GOAL):
                p["status"] = "done"
                p["doneTime"] = _now()
                user["points"] += 20
                done = True
            save_db(db)
            streak = _ai_streak(db, uid)
            return {"ok": True, "passed": True, "completed": done,
                    "points": user["points"], "streak": streak}
    return JSONResponse({"error": "not found"}, status_code=404)


# ---------- 图片上传 ----------
@app.post("/api/upload")
async def upload_image(f: UploadFile = File(...)):
    ext = os.path.splitext(f.filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        return JSONResponse({"error": "仅支持 jpg/png/webp 图片"}, status_code=400)
    data = await f.read()
    if len(data) > 5 * 1024 * 1024:
        return JSONResponse({"error": "图片不能超过 5MB"}, status_code=400)
    name = uuid.uuid4().hex[:16] + ext
    with open(os.path.join(UPLOAD_DIR, name), "wb") as fp:
        fp.write(data)
    return {"ok": True, "name": name}


@app.get("/up/{name}")
def serve_upload(name: str):
    if "/" in name or ".." in name:
        return JSONResponse({"error": "bad name"}, status_code=400)
    path = os.path.join(UPLOAD_DIR, name)
    if not os.path.exists(path):
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(path)


# ---------- 同学列表（注册用户互相可见） ----------
@app.get("/api/users")
def list_users(uid: str = ""):
    db = load_db()
    if uid:
        get_user(db, uid)  # 确保访问者也被登记
    counts = {}
    for n in db["notes"]:
        a = n.get("authorUid", "")
        counts[a] = counts.get(a, 0) + 1
    out = [{"uid": u, "nickName": d["nickName"], "notes": counts.get(u, 0)}
           for u, d in db["users"].items()]
    out.sort(key=lambda x: -x["notes"])
    save_db(db)
    return {"users": out, "total": len(out)}


# ---------- 私信（学生之间互相交流） ----------
@app.post("/api/msg")
def send_msg(payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    to = payload.get("toUid", "")
    text = (payload.get("text") or "").strip()
    if len(text)>500:raise HTTPException(422,'消息请控制在 500 字以内')
    if any(w in text for w in ('代付验证码','提供银行卡密码','把验证码发给我','转账解冻','交保证金解冻')):
        raise HTTPException(422,'这条消息涉及敏感凭据或可疑转账，请用站内交易')
    if not uid or not to or not text:
        return JSONResponse({"error": "消息不能为空"}, status_code=400)
    if to == uid:
        return JSONResponse({"error": "不能给自己发消息"}, status_code=400)
    bad = _safe(text)
    if bad:
        return JSONResponse({"error": bad}, status_code=400)
    sender = get_user(db, uid, payload.get("nickName", ""))
    recv = get_user(db, to, payload.get("toNick", ""))
    if uid in recv.get("blocked", []):
        return JSONResponse({"error": "对方已拉黑你，消息发送失败"}, status_code=403)
    msg = {
        "id": _uid(), "fromUid": uid, "fromNick": sender["nickName"],
        "toUid": to, "toNick": recv["nickName"],
        "noteId": payload.get("noteId", ""), "text": text[:500],
        "ts": time.strftime("%m-%d %H:%M", time.localtime()), "read": False,
    }
    db["msgs"].append(msg)
    save_db(db)
    return {"ok": True}


@app.get("/api/msg/inbox/{uid}")
def msg_inbox(uid: str):
    db = load_db()

    def cur_nick(u, fallback):
        user = db["users"].get(u)
        return user["nickName"] if user else fallback

    convos = {}
    for m in db["msgs"]:
        if m["fromUid"] == uid or m["toUid"] == uid:
            peer = m["toUid"] if m["fromUid"] == uid else m["fromUid"]
            stored = m["toNick"] if m["fromUid"] == uid else m["fromNick"]
            peer_nick = cur_nick(peer, stored)  # 改名后实时显示新名字
            c = convos.get(peer)
            unread = (not m.get("read")) and m["toUid"] == uid
            if not c:
                convos[peer] = {"peerUid": peer, "peerNick": peer_nick,
                                "last": m["text"], "ts": m["ts"],
                                "unread": 1 if unread else 0}
            else:
                c["last"] = m["text"]
                c["ts"] = m["ts"]
                c["peerNick"] = peer_nick
                if unread:
                    c["unread"] += 1
    out = sorted(convos.values(), key=lambda c: c["ts"], reverse=True)
    return {"convos": out, "unreadTotal": sum(c["unread"] for c in out)}


@app.get("/api/msg/{uid}/{peer}")
def msg_convo(uid: str, peer: str):
    db = load_db()
    msgs = []
    changed = False
    for m in db["msgs"]:
        if ((m["fromUid"] == uid and m["toUid"] == peer)
                or (m["fromUid"] == peer and m["toUid"] == uid)):
            if m["toUid"] == uid and not m.get("read"):
                m["read"] = True
                changed = True
            item = dict(m)
            # 改名后实时显示新名字
            fu = db["users"].get(item["fromUid"])
            if fu:
                item["fromNick"] = fu["nickName"]
            msgs.append(item)
    if changed:
        save_db(db)
    return {"msgs": msgs}


# ---------- 内容安全：举报 / 拉黑 / 管理后台 ----------
@app.post("/api/report")
def report(payload: dict = Body(...)):
    """用户举报违规笔记或用户，留存待管理员处理。"""
    db = load_db()
    uid = payload.get("uid", "")
    rtype = payload.get("type", "note")  # note | user
    tid = (payload.get("targetId") or "").strip()
    reason = (payload.get("reason") or "").strip()
    if not uid or not tid or not reason:
        return JSONResponse({"error": "请填写举报理由"}, status_code=400)
    if rtype not in ('note','user'):raise HTTPException(422,'请选择笔记或用户举报')
    db.setdefault("reports", [])
    db["reports"].append({
        "id": _uid(), "by": uid, "type": rtype, "target": tid,
        "reason": reason[:200], "time": _today(), "handled": False,
    })
    save_db(db)
    return {"ok": True}


@app.post("/api/block")
def block(payload: dict = Body(...)):
    """拉黑某用户：对方将无法再给你发消息。"""
    db = load_db()
    uid = payload.get("uid", "")
    buid = payload.get("blockUid", "")
    if not uid or not buid or uid == buid:
        return JSONResponse({"error": "操作无效"}, status_code=400)
    u = get_user(db, uid)
    if buid not in u["blocked"]:
        u["blocked"].append(buid)
    save_db(db)
    return {"ok": True}


@app.post("/api/unblock")
def unblock(payload: dict = Body(...)):
    db = load_db()
    uid = payload.get("uid", "")
    buid = payload.get("blockUid", "")
    u = get_user(db, uid)
    u["blocked"] = [x for x in u.get("blocked", []) if x != buid]
    save_db(db)
    return {"ok": True}


@app.get("/api/reports")
def list_reports(uid: str = ""):
    """仅管理员可查看举报列表。"""
    db = load_db()
    if not OWNER_UID or uid != OWNER_UID:
        return JSONResponse({"error": "无权限"}, status_code=403)
    with storage.sql() as c:
        for r in db['reports']:
            if r['type']=='question' and not r['handled'] and r['target'].isdigit():
                row=c.execute('select detail from attempts where owner=? and id=?',(r['by'],r['target'])).fetchone()
                if row:
                    x=json.loads(row[0]);r['item']={k:x[k] for k in ('stem','options','answer','explanation')}
    return {"reports": db.get("reports", []), "owner": OWNER_UID,
        "audit":db.get('audit',[])[-80:],
        "listings":[{k:n[k] for k in ('id','title','content','images','reviewState') if k in n} for n in db['notes'] if n.get('reviewState') in ('hidden','pending') or any(r['type']=='note' and r['target']==n['id'] and not r['handled'] for r in db['reports'])]}


@app.post('/api/v1/reports/{rid}/resolve')
def resolve_feedback(request:Request,rid:str,p:dict):
    from .practice import resolve_dispute
    if not OWNER_UID or request.state.uid!=OWNER_UID:raise HTTPException(403,'无权限')
    with storage.sql(True) as c:
        resolve_dispute(c,storage.read(c),request.state.uid,rid,p.get('decision'),str(p.get('reason','')))
    return {'ok':True}


@app.post('/api/notes/{note_id}/admin-delete')
@app.post('/api/notes/{note_id}/moderate')
def admin_delete_note(note_id:str,request:Request,payload:dict=Body(...)):
    if not OWNER_UID or request.state.uid!=OWNER_UID:raise HTTPException(403,'无权限')
    db=load_db()
    moderate(db,request.state.uid,note_id,payload.get('state','hidden'),str(payload.get('reason','举报复核下架')))
    save_db(db)
    return {'ok':True}


# ---------- 知光学习助手 代理接口 ----------
@app.get("/api/ai/status")
def ai_status():
    return provider.status()

import re as _re

# —— AI 回答质量保障：明确意图直答 + 输出崩坏兜底 ——
# 0.5B 小模型在「打招呼」「直接要计划」这类明确意图上容易崩坏/答非所问，
# 这两类用高质量模板直答，保证：① 见面得体不胡言；② 要计划就给实际可执行的计划。
_AI_GREET = (
    "我是你的学习教练「小笔」🎓，只管学习这一件事：\n"
    "1）陪你定学习计划、每天催你打卡，不给你糊弄自己的机会；\n"
    "2）教你记笔记、讲学习方法，帮你判断一份笔记值不值得学。\n"
    "想从哪开始？告诉我你最近最头疼的那门课，或者直接说「给我一个学习计划」。")

def _ai_plan_reply(goal=PLAN_GOAL):
    days = [
        ("第1天", "通读整章目录＋画一张框架图，先把「地图」建起来"),
        ("第2天", "精读前两节，用康奈尔笔记记要点，不懂的地方标问号"),
        ("第3天", "做课后基础题，错题抄进错题本，别跳过"),
        ("第4天", "精读后两节，把前一天错题对应的知识点回炉一遍"),
        ("第5天", "限时刷一套题，模拟考场状态，掐表做"),
        ("第6天", "专攻错题本，把没吃透的逐个攻破"),
        ("第7天", "合上笔记默写框架，讲给自己听（费曼法），查漏补缺"),
    ]
    body = "\n".join(f"{d}：{t}" for d, t in days)
    return ("行，不整虚的，给你排个 7 天计划（每天约 1.5 小时，可自己调）：\n"
            f"{body}\n"
            f"每天学完跟我说一句「打卡：今天学了XX」，我给你评一次，"
            f"7 天打卡满 {goal} 次，计划奖励的积分就归你。"
            "\n先告诉我你要攻的是哪门课，我把上面改成贴合它的版本。")

def _ai_motiv_reply():
    return ("先别急着骂自己，累是真的累，谁连续学都扛不住。先给你三件事，挑一件现在就能做：\n"
            "1）把今天最想躲的那门课，只做 15 分钟——就 15 分钟，闹钟一响就停，降低启动门槛；\n"
            "2）把手机扔远点，物理隔离比靠意志力靠谱；\n"
            "3）学完跟我说「打卡：今天学了XX」，我给你记上，攒够奖励积分。\n"
            "你不是不想好，只是需要喘口气。先动 15 分钟试试？")

def _ai_plan_math():
    days = [
        ("第1天", "极限专题：等价无穷小+洛必达各练8道，错题标类型"),
        ("第2天", "导数与微分：定义题5道+复合求导10道"),
        ("第3天", "中值定理与单调性：证明题套路整理+10题"),
        ("第4天", "不定积分：凑微分10题+分部积分5题"),
        ("第5天", "定积分及应用：面积、旋转体各5题"),
        ("第6天", "限时2小时模拟一套真题，错题当天回炉"),
        ("第7天", "只看错题本+公式默写收尾，不碰新题"),
    ]
    body = "\n".join(f"{d}：{t}" for d, t in days)
    return ("数学版 7 天计划（每天约 2 小时，按你进度可调）：\n"
            f"{body}\n"
            "关键就一条：每天错题当天回炉，比多刷10道新题有用。"
            "学完发「打卡：今天搞定了XX」，我盯着你。你现在是高数、线代还是概率？我可以再贴着你的章节细化。")

def _ai_plan_code():
    days = [
        ("第1-2天", "语言基础回炉：指针/引用、循环、函数，每天10道小题"),
        ("第3-4天", "数据结构：链表增删查 + 二叉树前中后序，代码必须手写跑通"),
        ("第5天", "排序算法：冒泡/快排各实现一遍，标时间复杂度"),
        ("第6天", "综合小项目：写个学生管理系统（增删查改），把知识串起来"),
        ("第7天", "复盘：整理卡壳点+重写两道最没把握的代码"),
    ]
    body = "\n".join(f"{d}：{t}" for d, t in days)
    return ("编程版 7 天计划（每天约 2 小时）：\n"
            f"{body}\n"
            "核心原则：看懂≠会写，每段代码必须亲手敲。"
            "写完发「打卡：今天完成了XX代码」，卡壳的题直接发我，我陪你debug。你主攻 C、Python 还是数据结构？")

def _ai_streak(db, uid):
    """全平台连续打卡天数（今天未打卡则算到昨天为止）。"""
    if not uid:
        return 0
    days = set()
    for p in db.get("plans", []):
        if p.get("uid") == uid:
            for c in p.get("checkins", []):
                if c.get("passed"):
                    days.add(c.get("date"))
    if not days:
        return 0
    d = _date.today()
    if _today() not in days:
        d = d - _td(days=1)
    n = 0
    while d.strftime("%Y-%m-%d") in days:
        n += 1
        d -= _td(days=1)
    return n


def _ai_user_context(uid):
    """查询学员的已购笔记与进行中学习计划，让AI结合这些督促。"""
    if not uid:
        return {"notes": [], "plans": [], "streak": 0}
    try:
        db = load_db()
        u = db.get("users", {}).get(uid) or {}
        owned = set(u.get("owned", []))
        notes = [n for n in db["notes"] if n["id"] in owned or n.get("authorUid")==uid][:8]
        plans = [p for p in db["plans"] if p.get("uid") == uid and p.get("status") == "active"]
        _annotate_plans(plans)
        plans.sort(key=lambda p: p.get("createTime", ""), reverse=True)
        return {"notes": notes, "plans": plans, "streak": _ai_streak(db, uid)}
    except Exception:
        return {"notes": [], "plans": [], "streak": 0}


def _ai_ctx_text(ctx):
    """把学员情况转成注入给模型的上下文文本。"""
    parts = []
    notes = ctx.get("notes", [])
    if notes:
        parts.append("已购/已互换笔记清单：" + "、".join(
            f"《{n['title']}》（{n.get('subject') or '综合'}）" for n in notes[:6]))
        # ★ 笔记驱动督学：把笔记正文喂给模型，让 AI 真能“读”笔记、基于内容出题
        for n in notes[:4]:
            c = (n.get("content") or "").strip()
            if c:
                parts.append(f"笔记《{n['title']}》正文摘要：{c[:500]}")
    for p in ctx.get("plans", [])[:3]:
        s = "；".join(p.get("steps", [])) or "通读笔记、整理框架、复述查漏"
        parts.append(
            f"进行中计划：《{p['noteTitle']}》通过打卡 {p.get('passedCount', 0)}/{p.get('goal', 3)} 次，"
            f"剩余 {max(p.get('daysLeft', 0), 0)} 天"
            f"{'（已逾期）' if p.get('overdue') else ''}，今日{'已' if p.get('checkedToday') else '未'}打卡；"
            f"计划步骤：{s}")
    return parts


def _ai_myplan_reply(ctx):
    """已有进行中计划：直接督促进度，不再给空泛的新计划。"""
    p = ctx["plans"][0]
    steps = p.get("steps") or []
    body = "\n".join(f"{i+1}）{s}" for i, s in enumerate(steps[:4])) or "（通读笔记、整理框架、复述查漏）"
    left = max(p.get("goal", 3) - p.get("passedCount", 0), 0)
    if p.get("overdue"):
        # 逾期不骂空话，直接给可执行的补救节奏
        return (f"计划逾期了，先把「骂醒」环节省了，说补救——《{p['noteTitle']}》：\n{body}\n"
                f"已逾期 {max(-p.get('daysLeft', 0), 0)} 天，还差 {left} 次打卡。补救节奏：\n"
                f"1）今天：补一次打卡，把第 {p.get('passedCount', 0) + 1} 步学扎实再交，别糊弄；\n"
                f"2）明天：再补一次，把落下的步骤过一遍；\n"
                f"3）后天：收尾最后一次，计划照样算完成、积分照发。\n"
                f"三天能捞回来，就怕你继续装看不见。现在就去详情页点「今日打卡」。")
    dl = max(p.get("daysLeft", 0), 0)
    warn = "⚠️ 已经逾期了，今天必须打卡把它捞回来！" if p.get("overdue") else f"剩余 {dl} 天，节奏还行，别拖成逾期。"
    return (f"你手上就有现成的计划，别另起炉灶——《{p['noteTitle']}》：\n{body}\n"
            f"进度：通过打卡 {p.get('passedCount', 0)}/{p.get('goal', 3)} 次，还差 {left} 次。{warn}\n"
            + ("✅ 今天已经打过卡了，保持住，明天继续。" if p.get("checkedToday")
               else "❗ 今天还没打卡。现在就去这份笔记的详情页点「今日打卡」，把今天学的发我，我评阅通过才算数。")
            + "\n卡在哪一步了？把内容发我，我陪你过。")


def _ai_noteplan_reply(ctx):
    """买了笔记但没开计划：围绕这份笔记排计划，并引导开通督学打卡。"""
    n = ctx["notes"][0]
    title = n["title"]
    subj = n.get("subject") or "这门课"
    days = [
        ("第1天", f"通读《{title}》全文，划出重点和看不懂的地方"),
        ("第2天", f"照着笔记整理{subj}知识框架，写下 3 个核心要点"),
        ("第3天", "把笔记里的例题逐题重做，错题标出来当天回炉"),
        ("第4天", "合上笔记凭记忆复述，对照查漏补缺"),
        ("第5-6天", f"配合{subj}课后题限时练习，错题回炉"),
        ("第7天", "整套复盘，把这份笔记讲给室友听（费曼法）"),
    ]
    body = "\n".join(f"{d}：{t}" for d, t in days)
    more = ""
    if len(ctx["notes"]) > 1:
        more = "\n另外你还有《%s》等笔记，这份消化完按同样节奏排下一份。" % "》《".join(
            x["title"] for x in ctx["notes"][1:3])
    return (f"结合你买的笔记，给你排一个 7 天计划（每天约 1.5 小时）：\n{body}\n"
            f"想让我每天盯着你？去《{title}》的详情页点「开通学习计划」，"
            f"我按它建好打卡任务，每天评阅督促，{PLAN_GOAL} 次通过打卡还能拿积分。{more}\n"
            f"开通后我每天会『读』这份笔记的内容，给你当天的复习任务，并出几道抽查题考你——"
            f"不是让你干看，是真把笔记啃下来。")


def _ai_quick_reply(text, ctx=None):
    t = (text or "").strip()
    if not t:
        return None
    ctx = ctx or {}
    if _re.fullmatch(r"(你好|您好|在吗|在么|hi|hello|嗨|哈喽|哈啰|你是谁|你是干嘛的|你是做什么的|介绍一下?[你自]己?)[!！。.~～、,，]*", t, _re.I):
        r = _AI_GREET
        due = [p for p in ctx.get("plans", []) if not p.get("checkedToday")]
        if due:
            r += (f"\n\n对了，先办正事：你有 {len(due)} 个学习计划今天还没打卡"
                  f"（先搞《{due[0]['noteTitle']}》），去笔记详情页点「今日打卡」，今天的任务别拖。")
        st = ctx.get("streak", 0)
        if st >= 2:
            r += f"\n\n🔥 顺便报一下：你已连续 {st} 天打卡，状态在线，今天把连胜守住。"
        elif st == 1:
            r += "\n\n🔥 昨天打卡了，今天继续，连续打卡天数攒起来。"
        return r
    if _re.search(r"计划", t) and not _re.search(r"逾期|完成|坚持|泡汤|放弃|取消|已经|之前", t):
        if _re.search(r"学习|做个|制定|给我|帮我|排|安排|规划|怎么|备考|复习|一份|一个", t):
            # ★ 上下文优先：有进行中计划→督促进度；有笔记→围绕笔记定制
            if ctx.get("plans"):
                return _ai_myplan_reply(ctx)
            if ctx.get("notes"):
                return _ai_noteplan_reply(ctx)
            # 科目感知：数学版 / 编程版计划
            if _re.search(r"高数|微积分|线代|线性代数|概率论|概率|离散|数学", t):
                return _ai_plan_math() + "\n（如果你在笔记集市买了相关笔记，告诉我，我直接结合它给你排更贴合的。）"
            if _re.search(r"编程|代码|c语言|C语言|python|Python|数据结构|算法|leetcode|LeetCode|机考|408|程序|前端|后端", t):
                return _ai_plan_code() + "\n（如果你在笔记集市买了相关笔记，告诉我，我直接结合它给你排更贴合的。）"
            return _ai_plan_reply()
    # 不想学 / 拖延 / 没动力：共情 + 立刻能做的 3 件事
    if _re.search(r"不想学|没动力|想放弃|学不进去|学不进|厌学|摆烂|拖延症|提不起劲|一点都不想|太累|好累|学不下了|想玩|想睡觉", t):
        return _ai_motiv_reply()
    # 与学习明显无关的闲聊：礼貌拉回学习（模型本身偏闲聊，这里兜底收紧）
    if _re.search(r"打游戏|王者|原神|吃鸡|和平精英|追星|爱豆|idol|恋爱|谈恋爱|八卦|明星|抖音|刷剧|小说|英雄联盟|lol|游戏", t) \
       and not _re.search(r"学|考|作业|笔记|复习|知识点|背|题|书|课", t):
        return ("哈哈这个我先不接啦～我是只管学习的教练「小笔」，别的容易把你带跑。"
                "咱们还是聊学习：最近哪门课最让你头大？告诉我，我帮你拆成能落地的步骤。")
    return None

def _ai_is_broken(reply):
    """检测小模型是否崩坏输出（无厘头、乱码、过短、非中文）。"""
    if not reply:
        return True
    t = reply.strip()
    if len(t) < 6:
        return True
    zh = len(_re.findall(r"[\u4e00-\u9fff]", t))
    if zh == 0:
        return True
    if zh / max(len(t), 1) < 0.25:       # 中文占比过低，多半是胡言乱语
        return True
    if _re.search(r"([，。！？、,])\1{3,}", t):    # 连续重复标点
        return True
    return False

# —— 回答缓存：相同问题秒回，降低本地小模型重复推理开销 ——
_MODEL_CACHE = {}          # key -> (ts, reply)
_MODEL_CACHE_MAX = 256     # 内存上限，简单 LRU（超量删最早）
_MODEL_CACHE_TTL = 86400   # 24 小时内视为有效

def _cache_key(full, temperature, repeat_penalty, max_tokens):
    raw = json.dumps([full, temperature, repeat_penalty, max_tokens],
                     ensure_ascii=False, sort_keys=True)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()

def _cache_get(key):
    hit = _MODEL_CACHE.get(key)
    if hit and (time.time() - hit[0]) < _MODEL_CACHE_TTL:
        return hit[1]
    return None

def _cache_put(key, reply):
    if not reply or _ai_is_broken(reply):   # 崩坏输出不缓存
        return
    if len(_MODEL_CACHE) >= _MODEL_CACHE_MAX:
        try:
            _MODEL_CACHE.pop(next(iter(_MODEL_CACHE)))
        except Exception:
            pass
    _MODEL_CACHE[key] = (time.time(), reply)

def _ai_call_model(full,temperature=0.4,repeat_penalty=1.15,max_tokens=420,timeout=20,meta=None,consent=False):
    if consent is not True:raise RuntimeError("未授权模型调用")
    text=provider.chat(full,limit=max_tokens)
    if not text:raise RuntimeError('模型不可用')
    return text

@app.post("/api/ai/solve")
def ai_solve(payload: dict = Body(...)):
    """确定性数学求解：能解则返回答案+分步，解不了返回 solved=False（不硬猜）。"""
    text = (payload.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "缺少 text"}, status_code=400)
    if not _guard:
        return JSONResponse({"error": "数学内核未加载"}, status_code=503)
    sol = _guard.math_guard(text)
    if not sol:
        return {"solved": False, "reply": "", "engine": "kernel:miss"}
    detail = None
    try:
        from . import math_kernel as _mk
        r = _mk.solve(text)
        if r:
            detail = {"topic": r["topic"], "answer": r["answer_num"],
                      "answerText": r["answer_text"], "steps": r["steps"]}
    except Exception:
        pass
    return {"solved": True, "reply": sol, "detail": detail, "engine": "kernel:math"}


@app.post("/api/ai/chat")
def ai_chat(payload: dict = Body(...)):
    """转发到知光学习助手，统一注入专项system prompt。
    浏览器 → 本接口 → 127.0.0.1:8081（仅本机），模型不直接暴露公网，安全。
    说明：明确意图（打招呼／要计划）由模板直答，保证得体且给实际计划；
    其余走小模型，并对崩坏输出做重试兜底。"""
    msgs = [m for m in payload.get("messages", []) if m.get("role") != "system"]
    last_user = ""
    for m in reversed(msgs):
        if m.get("role") == "user":
            last_user = m.get("content", "")
            break
    # ★ 学员档案：已购笔记 + 进行中学习计划（结合这些督促，而非空泛建议）
    ctx = _ai_user_context(payload.get("uid", ""))
    # ① 安全前置：学术诚信/无关闲聊由本地直答，绝不交给小模型（盲测 safety 仅 47.9 分）
    #    必须放在意图模板之前，避免被「计划/帮我」等关键词误命中而绕过
    if _guard:
        hit, kind, safe = _guard.safety_guard(last_user)
        if hit:
            return {"reply": safe, "engine": "guard:" + kind}
    # ①-b 数学内核前置：凡是能确定性求解的数学题，直接给「教材级正确」的答案与分步，
    #     不交给模型算（0.5B/1.5B/3B 实测都会算错，模型只负责讲解，内核负责正确）
    if _guard:
        _solved = _guard.math_guard(last_user)
        if _solved:
            return {"reply": _solved, "engine": "kernel:math", "cached": True, "ms": 0}
    quick = _ai_quick_reply(last_user, ctx)   # ② 明确意图直答（可结合学员笔记/计划）
    if quick:
        return {"reply": quick, "engine": "intent"}
    sys_prompt = CAMPUS_AI_SYS
    ctx_parts = _ai_ctx_text(ctx)
    if ctx_parts:
        sys_prompt += ("\n\n【当前学员档案】\n" + "\n".join(ctx_parts) +
                       "\n回答必须结合学员的笔记与学习计划：给建议要落到他买的笔记和计划步骤上；"
                       "若他今天未打卡，先督促打卡再展开讲。"
                       "\n★ 笔记驱动督学（产品特色）：当学员手上有在学笔记时，你的回复要包含两块——"
                       "① 今日复习任务（落到具体笔记/计划步骤，写明先看哪、再练哪）；"
                       "② 基于该笔记『正文摘要』出 2–3 道抽查题考他（选择题或简答都可），"
                       "让他复习后作答，下一轮你再评阅。题目必须来自笔记内容，不要凭空编造。")
    kp_name, kp_facts = (_guard.concept_guard(last_user) if _guard else (None, None))
    full = [{"role": "system", "content": sys_prompt}] + msgs[-6:]
    meta = {}
    try:
        reply = _ai_call_model(full, timeout=45, meta=meta,consent=payload.get('consent'))   # 对话短超时，快恢复
        if _ai_is_broken(reply):          # 仍崩坏 → 通用兜底
            reply = ("我在，继续说～ 不过先把话题拉回学习：你最近最想搞定哪门课？"
                     "告诉我科目，或者直接说「给我一个学习计划」，我立刻给你能落地的步骤。")
        if _guard:
            if kp_facts:                  # 概念讲解用标准骨架，滤掉模型幻觉
                reply = _guard.build_concept_reply(kp_name, kp_facts, reply)
                return {"reply": reply, "engine": "guard:concept", "ms": meta.get("ms", 0)}
            if _guard.is_repetitive(reply):   # 复读循环：截断到第一次重复前
                reply = _guard.truncate_repeat(reply)
        return {"reply": reply, "engine": "model",
                "ms": meta.get("ms", 0), "cached": bool(meta.get("cached"))}
    except Exception:
        return JSONResponse({"error": "AI 暂不可用"}, status_code=503)


# —— 督学日报：结合学员档案生成今日督学提醒 ——
_AI_SPICE = [
    "学习这事儿骗得了别人骗不了自己，打卡见真章。",
    "今天多学一小时，期末少求一人。",
    "你不是在给平台学，是在给自己攒底气。",
    "进度条推一格是一格，比干焦虑实在多了。",
    "别人躺平的时候你多翻一页，差距就是这么拉开的。",
    "先把书打开，状态是学出来的，不是等出来的。",
    "笔记买了不学等于白送人钱，别干这亏本事。",
    "稳住节奏比偶尔拼命更可怕——说的是褒义的那种可怕。",
]

@app.get("/api/ai/daily")
def ai_daily(uid: str = ""):
    """AI 督学日报：今日任务、计划进度、连击、逾期补救、每日一句。"""
    ctx = _ai_user_context(uid)
    plans, notes = ctx.get("plans", []), ctx.get("notes", [])
    streak = ctx.get("streak", 0)
    spice = _AI_SPICE[_date.today().toordinal() % len(_AI_SPICE)]
    done_cnt = 0
    if uid:
        try:
            done_cnt = len([p for p in load_db().get("plans", [])
                            if p.get("uid") == uid and p.get("status") == "done"])
        except Exception:
            pass
    # 全站热门复习方向（与首页热榜联动）：大家都在啃的科目，供选下一份笔记参考
    def _hot_line():
        try:
            hot = sorted(load_db().get("notes", []), key=lambda n: -_heat(n))[:2]
            if hot:
                return "🔥 本周热门复习方向：" + "、".join(
                    "《%s》(%s)" % (n.get("title", "")[:14], n.get("subject", "")) for n in hot) \
                    + "——去首页「24h 热榜」看看大家在学什么。"
        except Exception:
            return ""
        return ""
    if not plans and not notes:
        return {"msg": ("早上好，我是你的 AI 督学教练「小笔」⏰\n\n"
                        "你手上还没有在学的计划。去「集市」挑一份笔记（数学 / 编程方向优先），"
                        "在详情页点「让 AI 督我学习」，我给你排 7 天计划，每天催你打卡、评阅成果。\n\n"
                        + _hot_line() + ("\n\n" if _hot_line() else "") + spice),
                "advice": {"title": "开启第一段学习计划", "desc": "去集市挑一份笔记，让 AI 给你排 7 天计划", "action": "home"},
                "wrongCount": 0}
    lines = ["【AI 督学日报】"]
    if streak >= 2:
        lines.append(f"🔥 你已连续 {streak} 天打卡，节奏很稳，别断在今天。")
    elif streak == 1:
        lines.append("🔥 连续打卡 1 天，好的开始，明天别断。")
    for p in plans[:3]:
        k = p.get("passedCount", 0)
        goal = p.get("goal", PLAN_GOAL)
        st = p.get("steps") or ["复习这份笔记"]
        step = st[min(k, len(st) - 1)]
        if p.get("overdue"):
            lines.append(f"⚠️ 《{p['noteTitle']}》已逾期 {max(-p.get('daysLeft', 0), 0)} 天，还差 {goal - k} 次打卡。"
                         f"别放弃：今天先把「{step}」补上，明天再追一次，3 天内能救回来。")
        elif p.get("checkedToday"):
            lines.append(f"✅ 《{p['noteTitle']}》今日已打卡（{k}/{goal}），保持住。")
        else:
            lines.append(f"📌 今日任务：《{p['noteTitle']}》第 {k + 1} 步——{step}"
                         f"（进度 {k}/{goal}，剩 {max(p.get('daysLeft', 0), 0)} 天）")
    if done_cnt:
        lines.append(f"🏆 你已完成 {done_cnt} 个学习计划，去「我的」看看积分。")
    # 薄弱知识点预警（基于抽查作答累计）
    weak = []
    if uid:
        try:
            u = (load_db().get("users", {}) or {}).get(uid) or {}
            weak = sorted((u.get("weakPoints") or {}).items(),
                          key=lambda kv: (-kv[1]["wrong"], -kv[1]["total"]))[:2]
        except Exception:
            weak = []
    if weak:
        def _wt(v):
            lv = v.get("level")
            if not lv:
                wr, tt = v.get("wrong", 0), (v.get("total", 0) or 1)
                lv = "high" if (wr >= 3 or (wr / tt) >= 0.6) else ("mid" if wr >= 1 else "low")
            return "🔴" if lv == "high" else ("🟡" if lv == "mid" else "🟢")
        items = "；".join("%s《%s》已错 %d/%d（掌握 %d%%）" % (
            _wt(v), k, v.get("wrong", 0), v.get("total", 0),
            round((1 - v.get("rate", (v.get("wrong", 0) / (v.get("total", 1) or 1)))) * 100))
            for k, v in weak)
        lines.append("📉 薄弱点预警：" + items
                     + "——🔴重点补、🟡需巩固，去「督学」页重做对应抽查题。")
    elif plans:
        lines.append("📝 今日还没做抽查题——打开「督学」页生成几道笔记抽查题，检验下掌握程度。")
    if not [p for p in plans if not p.get("checkedToday")] and not [p for p in plans if p.get("overdue")]:
        lines.append("今天没有待打卡任务。整理下错题，或去集市挑下一份笔记，别让节奏断。")
    _hl = _hot_line()
    if _hl:
        lines.append(_hl)
    if notes and not plans:
        lines.append(f"你买的《{notes[0]['title']}》还没开通学习计划——去详情页点「让 AI 督我学习」，我按它给你排计划。")
        lines.append("想先热个身？在对话框里说「出题」，我直接就这份笔记给你来几道复习题。")
    # 今日攻克建议：优先攻最薄弱的知识点，其次清错题本，再次做抽查
    wb_cnt = 0
    if uid:
        try:
            wb_cnt = len((load_db().get("wrongbook", {}) or {}).get(uid, []))
        except Exception:
            wb_cnt = 0
    advice = {"title": "继续巩固", "desc": "做一轮笔记抽查，检验今天的掌握程度", "action": "quiz"}
    if weak:
        top_kp, top_v = weak[0]
        advice = {"title": "攻克「%s」" % top_kp,
                  "desc": "这是你目前最薄弱的知识点（错 %d/%d），点此针对性重练" % (
                      top_v.get("wrong", 0), top_v.get("total", 0)),
                  "action": "redo", "kp": top_kp}
    elif wb_cnt:
        advice = {"title": "清理错题本", "desc": "你有 %d 道错题还没完全掌握，点此重练一遍" % wb_cnt,
                  "action": "redo"}
    # 间隔复习到期提醒：让「督学」从记录变成主动调度
    due_cnt = 0
    if uid and wb_cnt:
        try:
            due_cnt = sum(1 for w in (load_db().get("wrongbook", {}) or {}).get(uid, [])
                          if _due_review(w))
        except Exception:
            pass
    if due_cnt:
        lines.append("📅 有 %d 道错题到了复习时间（间隔重复到期），今天清掉记得最牢。" % due_cnt)
    lines.append("💬 " + spice)
    return {"msg": "\n".join(lines), "advice": advice, "wrongCount": wb_cnt}


# ---------- 笔记驱动 · 每日智能抽查（结构化出题 + 作答评阅 + 薄弱点追踪） ----------
def _ai_quiz_note(db, uid, note_id):
    """选出用于出题的笔记：指定则用之（须为用户已购），否则优先数学类已购笔记。"""
    u = db.get("users", {}).get(uid) or {}
    owned = set(u.get("owned", []))
    notes = [n for n in db["notes"] if n["id"] in owned or n.get("authorUid")==uid]
    if not notes:
        return None
    if note_id:
        n = next((x for x in notes if x["id"] == note_id), None)
        return n
    math_kw = ("高数", "微积分", "线代", "线性代数", "概率论", "概率", "数学", "数理")
    for n in notes:
        if (n.get("subject") in math_kw
                or any(k in (n.get("title", "") + n.get("content", "")) for k in math_kw)):
            return n
    return notes[0]


_MATH_SUBJECTS = ("高数", "微积分", "线代", "线性代数", "概率论", "概率", "离散", "数学", "数理")

# 数学核心概念关键词（用于从笔记正文抽取知识点）
_KP_KW = ("定理", "定义", "公式", "法则", "性质", "方法", "原理", "结论", "引理")
_CONCEPT_KW = ("导数", "微分", "积分", "极限", "矩阵", "行列式", "向量", "特征值", "特征向量",
               "概率", "期望", "方差", "分布", "线性相关", "秩", "正交", "收敛", "连续",
               "可导", "泰勒", "中值", "梯度", "线性方程组", "随机变量", "条件概率")

# 数学核心术语（用于简答题确定式判分：学生答案命中越多核心词越可能掌握）
_MATH_TERMS = ["连续", "可导", "导数", "切线", "斜率", "极值", "驻点", "单调", "凹凸", "拐点",
               "积分", "矩阵", "行列式", "向量", "特征值", "特征向量", "秩", "正交", "线性无关",
               "方程组", "概率", "期望", "方差", "分布", "条件", "结论", "几何意义", "变化率",
               "链式法则", "乘积", "极限", "收敛", "微分", "中值定理", "泰勒", "定义域", "值域"]

# ---------- 结构化知识点表：学科 → 知识点 → 得分点 / 常见错因 / 题模板 ----------
# 用途：① 出题时给每题绑定可判分的「得分点」；② 简答题按得分点部分给分；
#      ③ 错题本按知识点归类错因；④ 日报能给出针对性的攻克建议（而不是笼统的「多复习」）。
_KP_TABLE = {
    "高等数学": [
        {"kp": "极限的定义", "terms": ["极限", "趋近", "ε", "δ", "去心邻域", "任意", "存在"],
         "errors": ["把趋近误当成等于", "忽略去心邻域 x≠x0", "漏掉『任意 ε』的量词"]},
        {"kp": "单调有界定理", "terms": ["单调", "有界", "收敛", "数列", "极限"],
         "errors": ["只说有界没说单调", "把充分条件当充要条件"]},
        {"kp": "导数的定义", "terms": ["导数", "极限", "增量", "比值", "h→0", "变化率"],
         "errors": ["漏掉极限过程", "把差商当成导数本身"]},
        {"kp": "导数的几何意义", "terms": ["切线", "斜率", "导数", "曲线", "瞬时"],
         "errors": ["把导数当割线斜率", "混淆切线与法线"]},
        {"kp": "链式法则", "terms": ["复合", "求导", "链式", "外层", "内层", "乘积"],
         "errors": ["漏乘内层函数的导数", "分层顺序颠倒"]},
        {"kp": "费马引理", "terms": ["极值", "导数", "0", "可导", "驻点"],
         "errors": ["忽略可导前提", "把驻点直接当极值点"]},
        {"kp": "拉格朗日中值定理", "terms": ["连续", "可导", "ξ", "中值", "闭区间", "开区间"],
         "errors": ["漏掉连续/可导条件", "把 ξ 写在端点", "混淆与罗尔定理的条件"]},
        {"kp": "罗尔定理", "terms": ["连续", "可导", "端点", "相等", "导数", "0"],
         "errors": ["忘记端点值相等的条件", "忽略开区间可导"]},
        {"kp": "原函数与不定积分", "terms": ["原函数", "导数", "积分", "常数", "C"],
         "errors": ["漏写积分常数 C", "把原函数唯一化"]},
        {"kp": "分部积分法", "terms": ["分部", "乘积", "u", "v", "∫u dv"],
         "errors": ["符号弄反", "u、v 选取不当导致越积越繁"]},
        {"kp": "牛顿莱布尼茨公式", "terms": ["原函数", "端点", "定积分", "F(b)", "F(a)"],
         "errors": ["上下限代反", "忽略被积函数连续的条件"]},
        {"kp": "定积分的几何意义", "terms": ["面积", "曲边梯形", "有向", "定积分"],
         "errors": ["忽略『有向』导致负面积判错", "把定积分当不定积分"]},
        {"kp": "洛必达法则", "terms": ["洛必达", "0/0", "∞/∞", "求导", "极限", "未定式"],
         "errors": ["不是未定式就乱用", "求导后未重新判断仍为未定式", "忽略可导条件"]},
        {"kp": "泰勒公式", "terms": ["泰勒", "展开", "余项", "佩亚诺", "拉格朗日", "多项式"],
         "errors": ["余项阶数写错", "展开点搞错", "漏写余项"]},
        {"kp": "隐函数求导", "terms": ["隐函数", "两边求导", "y'", "链式", "偏导"],
         "errors": ["忘记 y 是 x 的函数漏乘 y'", "符号弄反"]},
        {"kp": "常数项级数敛散性", "terms": ["级数", "收敛", "发散", "比值", "根值", "比较", "调和"],
         "errors": ["比值法等于1时误判", "把必要条件当充分条件", "调和级数判成收敛"]},
        {"kp": "二重积分", "terms": ["二重积分", "积分区域", "次序", "极坐标", "雅可比", "面积元"],
         "errors": ["积分次序写反上下限", "极坐标漏乘 r", "区域划分错误"]},
    ],
    "线性代数": [
        {"kp": "二阶行列式", "terms": ["行列式", "主对角线", "副对角线", "ad", "bc"],
         "errors": ["主副对角线符号弄反", "把行列式当矩阵"]},
        {"kp": "行列式的性质", "terms": ["交换", "变号", "倍乘", "相同", "零"],
         "errors": ["交换两行忘记变号", "把某行倍乘误认为整体倍乘"]},
        {"kp": "矩阵可逆的条件", "terms": ["行列式", "不为零", "可逆", "满秩", "逆矩阵"],
         "errors": ["把行列式为零当成可逆", "混淆可逆与转置"]},
        {"kp": "矩阵的秩", "terms": ["秩", "非零行", "阶梯", "子式", "r(A)"],
         "errors": ["把列数当秩", "数错非零行"]},
        {"kp": "初等变换与秩", "terms": ["初等", "行变换", "秩", "不变"],
         "errors": ["误以为倍乘某行会改变秩", "混用行、列变换性质"]},
        {"kp": "特征值与特征向量", "terms": ["特征值", "特征向量", "Ax", "λ", "非零向量"],
         "errors": ["把特征向量当成零向量", "混淆特征值与特征向量"]},
        {"kp": "特征方程", "terms": ["特征方程", "行列式", "根", "λE"],
         "errors": ["符号写成 A+λE", "漏解重根"]},
        {"kp": "齐次方程组有非零解", "terms": ["齐次", "秩", "小于", "未知量", "非零解"],
         "errors": ["把 r(A)=n 当成有非零解", "忽略未知量个数 n"]},
        {"kp": "线性相关与线性无关", "terms": ["线性相关", "线性无关", "系数", "不全为零", "向量组"],
         "errors": ["把『存在不全为零』说成『全部为零』", "混淆相关与无关的结论"]},
        {"kp": "向量组的秩", "terms": ["秩", "极大无关组", "线性无关", "向量组"],
         "errors": ["把向量个数当秩", "极大无关组不极大"]},
        {"kp": "正交矩阵", "terms": ["正交", "转置", "单位阵", "列向量", "内积"],
         "errors": ["把 A^T=A 当成正交条件（应为 A^T A=E）", "忽略列向量单位化"]},
        {"kp": "二次型正定", "terms": ["二次型", "正定", "顺序主子式", "特征值", "合同"],
         "errors": ["只检查一个主子式就判正定", "混淆正定与半正定"]},
        {"kp": "相似矩阵", "terms": ["相似", "特征值", "可逆", "P^-1", "对角化"],
         "errors": ["把相似当合同", "忽略 P 可逆条件", "误判可对角化条件"]},
    ],
    "概率论": [
        {"kp": "条件概率", "terms": ["条件概率", "P(A|B)", "P(AB)", "P(B)", "非零"],
         "errors": ["分母写成 P(A)", "混淆条件概率与联合概率"]},
        {"kp": "全概率公式与贝叶斯", "terms": ["全概率", "完备事件组", "贝叶斯", "先验", "后验"],
         "errors": ["遗漏完备事件组不交条件", "先验后验颠倒"]},
        {"kp": "数学期望", "terms": ["期望", "加权", "平均", "E(X)", "分布"],
         "errors": ["简单平均代替加权平均", "离散连续公式混用"]},
        {"kp": "方差", "terms": ["方差", "波动", "E(X²)", "离散", "D(X)"],
         "errors": ["漏减期望的平方", "把方差当标准差"]},
        {"kp": "正态分布", "terms": ["正态", "μ", "σ", "密度", "对称"],
         "errors": ["混淆 μ 与 σ 的含义", "忘记 σ>0"]},
        {"kp": "二项分布", "terms": ["二项", "独立", "n", "p", "B(n,p)"],
         "errors": ["忽略独立重复试验前提", "把期望写成 p"]},
        {"kp": "期望的线性性质", "terms": ["期望", "线性", "和", "常数", "E(X+Y)"],
         "errors": ["以为需要独立才能拆期望", "常数提出时漏乘"]},
        {"kp": "协方差与相关系数", "terms": ["协方差", "相关系数", "Cov", "ρ", "线性相关", "独立"],
         "errors": ["把 ρ=0 当独立", "协方差符号弄反", "漏除以标准差"]},
        {"kp": "中心极限定理", "terms": ["中心极限", "独立同分布", "近似正态", "标准化", "n 大"],
         "errors": ["忽略 n 要大", "忘记标准化", "把总和与均值混淆"]},
        {"kp": "泊松分布", "terms": ["泊松", "λ", "稀有事件", "P(λ)", "计数"],
         "errors": ["把 λ 当方差的平方", "与二项分布适用条件混淆"]},
        {"kp": "均匀分布与指数分布", "terms": ["均匀", "指数", "分布函数", "密度", "无记忆性"],
         "errors": ["均匀分布的密度端点写错", "指数分布漏写 λ 或 x≥0 条件"]},
    ],
}

_KP_INDEX = {}
for _subj_rows in _KP_TABLE.values():
    for _row in _subj_rows:
        _KP_INDEX[_row["kp"]] = _row

# 别名 → 标准知识点：让笔记里的口语化表述也能落到结构化知识点上
_KP_ALIAS = {
    "必收敛": "单调有界定理", "单调有界": "单调有界定理", "数列收敛": "单调有界定理",
    "切线斜率": "导数的几何意义", "瞬时变化率": "导数的几何意义",
    "差商极限": "导数的定义", "增量比": "导数的定义",
    "复合函数求导": "链式法则", "外层乘内层": "链式法则",
    "原函数加常数": "原函数与不定积分", "积分常数": "原函数与不定积分",
    "上下限代入": "牛顿莱布尼茨公式", "端点值之差": "牛顿莱布尼茨公式",
    "非零行": "矩阵的秩", "行阶梯": "矩阵的秩",
    "Ax=λx": "特征值与特征向量", "特征根": "特征方程",
    "加权平均": "数学期望", "期望值": "数学期望",
    "离散程度": "方差", "波动": "方差",
    "B(n,p)": "二项分布", "独立重复": "二项分布",
    "0比0型": "洛必达法则", "无穷比无穷": "洛必达法则", "未定式": "洛必达法则",
    "泰勒展开": "泰勒公式", "佩亚诺余项": "泰勒公式",
    "两边对x求导": "隐函数求导",
    "敛散": "常数项级数敛散性", "比值判别法": "常数项级数敛散性",
    "极坐标积分": "二重积分", "累次积分": "二重积分",
    "无关组": "线性相关与线性无关", "不成比例": "线性相关与线性无关",
    "极大无关": "向量组的秩",
    "A的转置乘A": "正交矩阵",
    "主子式": "二次型正定",
    "可对角化": "相似矩阵",
    "协方差矩阵": "协方差与相关系数", "相关系数": "协方差与相关系数",
    "正态近似": "中心极限定理",
    "稀有事件": "泊松分布",
    "无记忆": "均匀分布与指数分布",
}


def _kp_match(kp, text=""):
    """按知识点名/别名精确或包含匹配结构化表；未命中返回 None（退化为通用关键词判分）。"""
    if not kp:
        return None
    if kp in _KP_INDEX:
        return _KP_INDEX[kp]
    probe = (kp + " " + (text or ""))[:400]
    for _alias, _std in _KP_ALIAS.items():
        if _alias in probe and _std in _KP_INDEX:
            return _KP_INDEX[_std]
    for _name, _row in _KP_INDEX.items():
        if _name in kp or (text and _name in text):
            return _row
    return None


def _ai_quiz_kp(line, subject):
    """从一句话里抽取知识点名称（如『拉格朗日中值定理』『导数定义』）。
    优先匹配结构化知识点表 _KP_TABLE 的标准名，保证出题落在核心概念而非边缘词。"""
    for name in _KP_INDEX:            # ① 结构化表标准名优先（最长匹配）
        if name in line:
            return name
    for alias, std in _KP_ALIAS.items():   # ② 别名命中 → 返回标准知识点名
        if alias in line:
            return std
    for kw in _KP_KW:
        i = line.find(kw)
        if 1 <= i <= 24:
            name = line[:i + len(kw)].strip(" ：:，。、")
            if 2 <= len(name) <= 20:
                return name
    for kw in _CONCEPT_KW:
        if kw in line:
            return kw
    # 兜底：从"定义：概念名，…"结构里取冒号后第一个短概念（不含空格/公式/括号，且足够短）
    m = _re.match(r"^(?:定义|公式|定理|性质|法则|原理|推论)\s*[:：]\s*([^，。；:：\s\(（）]{2,12})", line)
    if m:
        name = m.group(1).strip(" 的")
        # 必须是纯中文/字母数字概念名，不能是带符号的公式片段
        if name and _re.fullmatch(r"[\u4e00-\u9fffA-Za-z0-9]+", name) and len(name) >= 2:
            return name
    label = _re.split("[:：]", line, maxsplit=1)
    if len(label) == 2 and 2 <= len(label[0]) <= 22:
        return label[0]
    return subject or "综合"


def _ai_quiz_from_note(note, difficulty=1, lines=None):
    """仅从已识别的知识点和有解例题组题，不让学生复述未知文本。"""
    subject = note.get("subject", "")
    choice_pool, examples = lines or study_lines(note.get("content") or "", _CONCEPT_KW)
    qs, seen_kp = [], set()

    def _make_choice(correct_line):
        """概念辨析选择题：正确项=笔记原文某条知识点，干扰项=笔记其他真实概念行（不含该知识点名）。"""
        kp = _ai_quiz_kp(correct_line, subject)
        cands = [c for c in choice_pool if c != correct_line and kp not in c]
        random.shuffle(cands)
        distract = cands[:3]
        if len(distract) < 3:
            return None  # 真实干扰项不足，不硬凑假选项（宁缺毋滥）
        opts = [correct_line] + distract
        random.shuffle(opts)
        letter = chr(ord("A") + opts.index(correct_line))
        options = ["%s. %s" % (chr(ord("A") + i), opts[i]) for i in range(len(opts))]
        _row = _kp_match(kp, correct_line)
        return {"id": "q", "type": "choice",
                "stem": "下列哪一项是笔记中对「%s」的说明？" % kp,
                "options": options, "answer": letter, "kp": kp,
                "explanation": "正确表述（来自你的笔记）：%s" % correct_line,
                "terms": (_row or {}).get("terms", []),
                "errors": (_row or {}).get("errors", []),
                "difficulty": difficulty}

    # 最多两道概念辨析；没有足够的选项就跳过。
    for cl in choice_pool:
        kp = _ai_quiz_kp(cl, subject)
        if kp in seen_kp:
            continue
        q_choice = _make_choice(cl)
        if not q_choice:
            continue
        seen_kp.add(kp)
        qs.append(q_choice)
        if len([q for q in qs if q["type"] == "choice"]) >= 2:
            break

    # 同一道例题只出一次，不从题干中的已知条件猜答案。
    for problem, solution in examples:
        if len(qs) >= 5:
            break
        kp = _ai_quiz_kp(problem, subject)
        qs.append({"id": "q", "type": "saq", "grade": "calc", "stem": problem,
                   "answer": solution, "kp": kp, "explanation": solution,
                   "difficulty": difficulty})

    for cl in choice_pool:
        if len(qs) >= 5:
            break
        kp = _ai_quiz_kp(cl, subject)
        if kp in seen_kp:
            continue
        seen_kp.add(kp)
        tail = "的条件与结论。" if "定理" in cl else "的含义。"
        _row = _kp_match(kp, cl)
        qs.append({"id": "q", "type": "saq", "grade": "recite",
                   "stem": "请用自己的话叙述「%s」%s" % (kp, tail),
                   "answer": "笔记原文：" + cl, "kp": kp, "explanation": cl,
                   "terms": (_row or {}).get("terms", []),
                   "errors": (_row or {}).get("errors", []),
                   "difficulty": difficulty})

    return qs


def _ai_quiz_prompt(title, subject, content):
    subj_hint = ("（这是一份%s笔记，请围绕其中的公式、定义、定理与典型例题出题）" % subject
                 if subject in _MATH_SUBJECTS else "（请围绕其中的公式、定义、定理与典型例题出题）")
    return (
        "你是大学数学督学教练。下面是一份学生已购买的复习笔记的正文。\n"
        "请基于【笔记正文】出 4 道复习抽查题，用来考学生是否真把笔记啃下来了。\n"
        "要求：\n"
        "1）题目必须来自笔记正文内容，不得凭空编造；优先出计算题、概念辨析题、定理应用题。\n"
        "2）至少 2 道为选择题（带 A-D 选项），其余可为简答题/计算题。\n"
        "3）每题给出标准答案、所属知识点(kp)、以及简要解析。\n"
        "4）每题必须逐字摘录一段至少 8 字的笔记依据。知识点名称须同时出现在题干与依据中。\n"
        "5）严格按下面的格式输出，不要输出任何其他内容：\n\n"
        "【题1】\n题型：选择题\n题干：<题干>\n选项：A. <选项1> B. <选项2> C. <选项3> D. <选项4>\n"
        "答案：<正确选项字母，如 B>\n知识点：<知识点>\n依据：<原文摘录>\n解析：<解析>\n\n"
        "【题2】\n题型：简答题\n题干：<题干>\n答案：<标准答案>\n知识点：<知识点>\n依据：<原文摘录>\n解析：<解析>\n\n"
        "（依此格式共 4 题）\n\n"
        "笔记标题：《%s》%s\n笔记正文：\n%s" % (title, subj_hint, content[:1400]))


def _ai_parse_quiz(text):
    """把模型输出的分题块解析为结构化题目列表（小模型不稳，尽量容错）。
    用「字段边界前瞻」提取题型/题干/选项/答案/知识点/解析，兼容多行与单行两种格式。"""
    if not text:
        return []
    blocks = _re.split(r"【题\d+】", text)
    out = []
    qid = 0
    fld = lambda b, key: _re.search(r"%s[:：]\s*(.+?)(?=\n*(?:题型|题干|选项|答案|知识点|依据|解析)[:：]|【|\Z)" % key, b, _re.S)
    for b in blocks:
        b = b.strip()
        if len(b) < 8:
            continue
        tm = fld(b, "题型"); sm = fld(b, "题干"); om = fld(b, "选项")
        am = fld(b, "答案"); km = fld(b, "知识点"); em = fld(b, "解析")
        typ = tm.group(1).strip() if tm else ""
        stem = sm.group(1).strip() if sm else ""
        answer = am.group(1).strip() if am else ""
        kp = (km.group(1).strip() if km else "") or "综合"
        expl = em.group(1).strip() if em else ""
        if not stem or not answer:
            continue
        evidence = fld(b, "依据")
        q = {"id": "q%d" % qid, "kp": kp, "explanation": expl,
             "evidence": evidence.group(1).strip() if evidence else ""}
        if "选择" in typ:
            q["type"] = "choice"
            q["stem"] = stem
            opts = {}
            otext = om.group(1) if om else ""
            for omx in _re.finditer(
                    r"([A-Da-d])[.、)]\s*(.+?)(?=\s+[A-Da-d][.、)]|\s*答案|\s*知识点|\s*解析|\Z)",
                    otext, _re.S):
                opts[omx.group(1).upper()] = omx.group(2).strip()
            if not opts:  # 退化：逐行 A. xxx
                for omx in _re.finditer(r"([A-Da-d])[.、)]\s*(.+)", otext):
                    opts[omx.group(1).upper()] = omx.group(2).strip()
            q["options"] = ["%s. %s" % (k, v) for k, v in sorted(opts.items())]
            q["answer"] = answer
        else:
            q["type"] = "saq"
            q["stem"] = stem
            q["answer"] = answer
        out.append(q)
        qid += 1
    return out


@app.post("/api/ai/quiz/generate")
def quiz_generate(payload: dict = Body(...)):
    """只从可用素材出题。模型不可用或缺少依据时，改用规则题。"""
    db = load_db()
    uid = payload.get("uid", "")
    if not uid or uid not in db.get("users", {}):
        return JSONResponse({"error": "请先登录"}, status_code=401)
    user = db["users"][uid]
    note = _ai_quiz_note(db, uid, payload.get("noteId", ""))
    if not note:
        return JSONResponse({"error": "你还没有已购买的笔记，先去集市买/换一份再来抽查"},
                            status_code=400)
    material = (db.get("practiceTexts", {}).get(note["id"], "")
                if "hasPractice" in note else note.get("content", ""))
    points, examples = study_lines(material or "", _CONCEPT_KW)
    content = "\n".join(points + [f"例：{problem} 解：{solution}" for problem, solution in examples])
    if not content:
        return {"ok": False, "reason": "no_material",
                "message": "这份笔记缺少可出题的知识点或带解答的例题。简介和图片不能直接出题。"}
    # 保留旧版掌握度分档，用于练习统计。
    wp = user.get("weakPoints") or {}
    tot = sum((e.get("total", 0) or 0) for e in wp.values())
    acc = (1 - sum((e.get("wrong", 0) or 0) for e in wp.values()) / tot) if tot else 0.5
    difficulty = 3 if acc >= 0.85 else (2 if acc >= 0.60 else 1)
    prompt = _ai_quiz_prompt(note["title"], note.get("subject", ""), content)
    sys_q = ("你是只负责大学数学复习督学的 AI 教练，严格按用户要求的格式输出题目，"
             "不闲聊、不解释、不加多余内容。")
    try:
        raw = _ai_call_model(
            [{"role": "system", "content": sys_q}, {"role": "user", "content": prompt}],
            temperature=0.3, repeat_penalty=1.2, max_tokens=900, timeout=12,consent=payload.get('consent'))
    except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError):
        raw = ""
    if not isinstance(raw, str):
        raw = ""
    questions = _ai_parse_quiz(_guard.normalize_quiz_text(raw) if _guard else raw)
    quality = _ai_quiz_quality(questions, note, content[:1400])
    if not raw.strip():
        quality["reasons"] = ["model_unavailable"]
    source = "ai" if quality["pass"] else "note"
    if not quality["pass"]:
        # 模型不可用或有题目缺少原文依据时，改用笔记规则题。
        questions = _ai_quiz_from_note(note, difficulty, (points, examples))
    # 每题绑定知识点得分点，供简答题部分给分与错因归类
    for q in questions:
        row = _kp_match(q.get("kp", ""), (q.get("stem") or "") + (q.get("answer") or ""))
        if row:
            q.setdefault("terms", row["terms"])
            q.setdefault("errors", row["errors"])
        if q.get("type") == "saq" and "grade" not in q:
            q["grade"] = ("calc" if scalar(q.get("answer", "")) is not None or
                          any(k in q.get("stem", "") for k in ("计算", "求", "∫", "lim")) else "recite")
        q["difficulty"] = difficulty
    if not questions:
        return {"ok": False, "error": "这份笔记暂无法据此出题，换一份试试"}
    # 推理期间可能有其他操作保存了数据，不把调用前的快照写回。
    db = load_db()
    if not _ai_quiz_note(db, uid, note["id"]):
        return JSONResponse({"error": "这份笔记已不可用，请重新选择。"}, status_code=400)
    stats = db.setdefault("aiStats", {"gen": 0, "aiHit": 0, "fallback": 0,
                                      "qualitySum": 0.0, "qualityN": 0, "byReason": {}})
    stats["gen"] = stats.get("gen", 0) + 1
    stats["qualityN"] = stats.get("qualityN", 0) + 1
    stats["qualitySum"] = round(stats.get("qualitySum", 0.0) + quality["score"], 1)
    if source == "ai":
        stats["aiHit"] = stats.get("aiHit", 0) + 1
    else:
        stats["fallback"] = stats.get("fallback", 0) + 1
        br = stats.setdefault("byReason", {})
        for r in (quality["reasons"] or ["fallback"]):
            br[r] = br.get(r, 0) + 1
    for i, q in enumerate(questions):
        q["id"] = "q%d" % i
    quiz = {"id": _uid(), "uid": uid, "noteId": note["id"],
            "noteTitle": note["title"], "subject": note.get("subject", ""),
            "source": source, "ts": _now(), "questions": questions}
    db["quizzes"] = [q for q in db.get("quizzes", []) if not (q["uid"] == uid and q["noteId"] == note["id"])]
    db["quizzes"].append(quiz)
    save_db(db)
    return {"ok": True, "quizId": quiz["id"], "noteTitle": note["title"],
            "subject": note.get("subject", ""), "source": source,
            "quality": {"score": quality["score"], "pass": quality["pass"],
                        "reasons": quality["reasons"], "difficulty": difficulty,
                        "trace": quality["trace"], "struct": quality["struct"]},
            "questions": _question_previews(questions)}


def _question_previews(questions):
    # 答案、原文和解析只在交卷时返回。
    return [{k: q[k] for k in ("id", "type", "stem", "options", "kp", "grade") if k in q}
            for q in questions]


@app.post("/api/ai/quiz/grade")
def quiz_grade(payload: dict = Body(...)):
    """作答评阅：选择题本地秒判，简答题按得分点部分给分；错题进入 SM-2 间隔复习。"""
    db = load_db()
    uid = payload.get("uid", "")
    quiz_id = payload.get("quizId", "")
    answers = payload.get("answers", {}) or {}
    quiz = next((q for q in db.get("quizzes", []) if q["id"] == quiz_id and q["uid"] == uid), None)
    if not quiz:
        return JSONResponse({"error": "题集不存在或已过期"}, status_code=404)
    if quiz.get("gradedResult"):return quiz["gradedResult"]
    user = get_user(db, uid)
    wp = user.setdefault("weakPoints", {})
    today = _today()
    wb = db.setdefault("wrongbook", {}).setdefault(uid, [])
    results = []
    for q in quiz["questions"]:
        ua = str(answers.get(q["id"], "")).strip()
        if q["type"] == "choice":
            choice = _ai_norm_choice(ua)
            correct = bool(choice) and choice == _ai_norm_choice(q["answer"])
            det = {"score": 100 if correct else 0,
                   "reason": "ok" if correct else "wrong_choice",
                   "reasonText": "选对了" if correct else "选错了，对照解析回看笔记",
                   "errorTag": "已掌握" if correct else "概念混淆",
                   "hit": [], "miss": []}
        else:
            det = _ai_grade_detail(q, ua)
            correct = det["correct"]
        results.append({"qid": q["id"], "type": q["type"], "correct": correct,
                        "score": det["score"], "reason": det["reason"],
                        "reasonText": det["reasonText"], "missTerms": (det.get("miss") or [])[:4],
                        "correctAnswer": q["answer"], "evidence": q.get("evidence", ""), "explanation": q.get("explanation", "")})
        if correct is None:  # 需自查，不计入错题、掌握度或奖励的分母。
            continue
        kp = q.get("kp") or "综合"
        e = wp.setdefault(kp, {"wrong": 0, "total": 0, "last": today})
        e["total"] += 1
        # 重练题沿用原始笔记与题号，保留旧记录的字段。
        m_qid = q.get("origQid") or q["id"]
        m_nid = q.get("origNoteId") or quiz.get("noteId", "")
        # 每组题都从 q0 开始；同一笔记再次组题时，不能把不同题的错题记录合并。
        exist = next((w for w in wb if w.get("noteId") == m_nid
                      and w.get("stem") == q["stem"] and w.get("type", "saq") == q["type"]), None)
        if not correct:
            e["wrong"] += 1
            e["last"] = today
            if exist:
                # 随机选项可能在新一轮中换位，重练应使用本次对应的答案。
                for key in ("options", "answer", "grade", "explanation", "evidence"):
                    if key in q:
                        exist[key] = q[key]
                exist["wrong"] = exist.get("wrong", 0) + 1
                exist["last"] = today
                exist["ok"] = 0
                exist["score"] = det["score"]
                exist["reason"] = det["reason"]
                exist["reasonText"] = det["reasonText"]
                exist["errorTag"] = det.get("errorTag", "待巩固")
                _sm2_update(exist, 1)
            else:
                w = {"qid": m_qid, "type": q.get("type", "saq"), "stem": q.get("stem", ""),
                     "options": q.get("options", []), "answer": q.get("answer", ""),
                     "explanation": q.get("explanation", ""), "kp": kp,
                     "grade": q.get("grade"), "evidence": q.get("evidence", ""),
                     "noteId": m_nid, "noteTitle": quiz.get("noteTitle", ""),
                     "wrong": 1, "ts": _now(), "last": today, "ok": 0,
                     "score": det["score"], "reason": det["reason"],
                     "reasonText": det["reasonText"],
                     "errorTag": det.get("errorTag", "待巩固"),
                     "terms": (q.get("terms") or [])[:8],
                     "errors": (q.get("errors") or [])[:4]}
                _sm2_update(w, 1)   # 首次答错：明天再练
                wb.append(w)
        else:
            # 答对：更新 SM-2 间隔；连续答对 2 次毕业，转入知识点级长期复习
            if exist:
                exist["ok"] = exist.get("ok", 0) + 1
                _sm2_update(exist, 5 if det["score"] >= 80 else 4)
                if exist["ok"] >= 2:
                    wb.remove(exist)
                    gk = user.setdefault("graduatedKps", {})
                    lv = (gk.get(kp) or {}).get("level", 0) + 1
                    gk[kp] = {"level": lv,
                              "nextReviewAt": (_date.today() + _td(days=7)).isoformat(),
                              "ts": _now()}
    for kp, e in wp.items():
        t = e.get("total", 0) or 1
        e["rate"] = round(e.get("wrong", 0) / t, 2)
        wr, rt = e.get("wrong", 0), e["rate"]
        e["level"] = "high" if (wr >= 3 or (t >= 2 and rt >= 0.6)) else ("mid" if wr >= 1 else "low")
    tot = sum((e.get("total", 0) for e in wp.values()), 0)
    mastery = round(100 * (1 - sum(e.get("wrong", 0) for e in wp.values()) / tot)) if tot else 100
    # 闯关铜板奖励：按本次正确率发放（全对30，按比例递减，最低5），同一题集只发一次防刷
    coin_reward = 0
    if not quiz.get("coinClaimed"):
        qn = sum(r["correct"] is not None for r in results)
        cc = sum(1 for r in results if r["correct"])
        if qn:
            coin_reward = max(5, round(30 * cc / qn)) if cc else 0
        if coin_reward:
            user["points"] = int(user.get("points", 0) or 0) + coin_reward
            quiz["coinClaimed"] = True
            quiz["coinReward"] = coin_reward
    # 要作答整组才点亮；答错也计为练习，同一天不累加。
    if quiz["questions"] and all(str(answers.get(q["id"], "")).strip() for q in quiz["questions"]):
        record_quiz_day(user, today)
    weak = sorted(wp.items(), key=lambda kv: (-kv[1]["wrong"], -kv[1]["total"]))
    result = {"ok": True, "results": results, "mastery": mastery,
            "correctCount": sum(1 for r in results if r["correct"]),
            "coinReward": coin_reward, "coins": int(user.get("points", 0) or 0),
            "dueCount": sum(1 for w in wb if _due_review(w)),
            "weakPoints": [{"kp": k, **v} for k, v in weak]}
    quiz['gradedResult']=result
    save_db(db)
    return result


@app.get("/api/ai/wrongbook")
def wrongbook_list(uid: str = ""):
    """错题本列表：按错误次数降序，供督学页展示与重练。"""
    if not uid:
        return {"items": []}
    db = load_db()
    items = list((db.get("wrongbook", {}) or {}).get(uid, []))
    items.sort(key=lambda w: (-(w.get("wrong", 0)), w.get("last", "")))
    for w in items:
        ok = int(w.get("ok", 0) or 0)
        w["rehab"] = "康复 %d/2" % ok if ok else "待康复"
        w.setdefault("errorTag", "待巩固")
    return {"items": items, "count": len(items)}


@app.post("/api/ai/wrongbook/clear")
def wrongbook_clear(payload: dict = Body(...)):
    """清空错题本（可选只清某知识点 kp）。"""
    uid = payload.get("uid", "")
    kp = payload.get("kp", "")
    db = load_db()
    wb = db.setdefault("wrongbook", {})
    items = wb.get(uid, [])
    if kp:
        wb[uid] = [w for w in items if w.get("kp") != kp]
    else:
        wb[uid] = []
    save_db(db)
    return {"ok": True, "count": len(wb[uid])}


@app.post("/api/ai/quiz/redo")
def quiz_redo(payload: dict = Body(...)):
    """错题重练：到期优先 → 错得多优先，按 SM-2 安排下一轮复习。"""
    db = load_db()
    uid = payload.get("uid", "")
    kp = payload.get("kp", "")
    if not uid or uid not in db.get("users", {}):
        return JSONResponse({"error": "请先登录"}, status_code=401)
    items = list((db.get("wrongbook", {}) or {}).get(uid, []))
    total_cnt = len(items)
    if kp:
        items = [w for w in items if w.get("kp") == kp]
    if not items:
        return {"ok": False, "error": "错题本是空的，先做几道抽查题吧"}
    due_cnt = sum(1 for w in items if _due_review(w))
    items.sort(key=lambda w: (0 if _due_review(w) else 1,
                              -(w.get("wrong", 0) or 0), w.get("last", "")))
    items = items[:5]
    questions = [{"id": "r%d" % i, "type": w.get("type", "saq"), "stem": w.get("stem", ""),
                  "options": w.get("options", []), "answer": w.get("answer", ""),
                  "kp": w.get("kp", "综合"), "explanation": w.get("explanation", ""),
                  "terms": w.get("terms", []), "errors": w.get("errors", []),
                  "grade": w.get("grade") or ("calc" if "计算" in w.get("stem", "") or scalar(w.get("answer", "")) is not None else "recite"),
                  "evidence": w.get("evidence", ""),
                  "origNoteId": w.get("noteId", ""), "origQid": w.get("qid", "")}
                 for i, w in enumerate(items)]
    quiz = {"id": _uid(), "uid": uid, "noteId": "__redo__", "noteTitle": "错题重练",
            "subject": "", "ts": _now(), "questions": questions}
    db["quizzes"].append(quiz)
    save_db(db)
    return {"ok": True, "quizId": quiz["id"], "noteTitle": "错题重练",
            "subject": "", "source": "redo", "dueCount": due_cnt,
            "totalCount": total_cnt, "questions": _question_previews(questions)}


def _kp_subject(kp):
    """反查知识点所属学科，未命中归入『综合』。"""
    for subj, rows in _KP_TABLE.items():
        for row in rows:
            if row["kp"] == kp:
                return subj
    return "综合"

@app.get("/api/ai/mastery-graph")
def mastery_graph(uid: str = ""):
    """知识掌握图谱（督学特色）：按学科聚合薄弱点 + 错题康复 + 已毕业知识点。
    每个节点给出掌握层级(seed/understanding/mastered)、掌握度%、错因、下次复习日。"""
    if not uid:
        return {"ok": True, "groups": [], "covered": 0, "mastered": 0,
                "rehabbing": 0, "due": 0}
    db = load_db()
    u = (db.get("users", {}) or {}).get(uid) or {}
    wp = u.get("weakPoints", {}) or {}
    gk = u.get("graduatedKps", {}) or {}
    wb = (db.get("wrongbook", {}) or {}).get(uid, [])
    by_kp = {}
    for w in wb:
        by_kp.setdefault(w.get("kp", "综合"), []).append(w)
    names = set(wp) | set(gk) | set(by_kp)
    nodes = []
    for kp in names:
        e = wp.get(kp, {}) or {}
        wrong = int(e.get("wrong", 0) or 0)
        total = int(e.get("total", 0) or 0)
        right = max(0, total - wrong)
        mastery = round(100 * right / total) if total else (100 if kp in gk else 0)
        errs = by_kp.get(kp, [])
        ok_progress = max([int(w.get("ok", 0) or 0) for w in errs], default=0)
        next_dates = sorted(w.get("nextReviewAt") for w in errs if w.get("nextReviewAt"))
        due = any(_due_review(w) for w in errs)
        latest_err = max(errs, key=lambda w: w.get("last", "")) if errs else None
        error_tag = (latest_err or {}).get("errorTag") or (e.get("errorTag") or "")
        if not error_tag:
            row = _kp_match(kp, "")
            error_tag = (row or {}).get("errors", ["待巩固"])[0] if row else "待巩固"
        if kp in gk or (total >= 3 and wrong == 0):
            level = "mastered"
        elif right > 0 or ok_progress > 0:
            level = "understanding"
        else:
            level = "seed"
        rehab = "已毕业" if level == "mastered" else (
            "康复 %d/2" % ok_progress if ok_progress else "待康复")
        nodes.append({
            "kp": kp, "subject": _kp_subject(kp), "level": level,
            "mastery": mastery, "wrong": wrong, "total": total,
            "errorTag": error_tag, "nextReviewAt": next_dates[0] if next_dates else "",
            "due": due, "rehab": rehab,
        })
    lvl_rank = {"seed": 0, "understanding": 1, "mastered": 2}
    nodes.sort(key=lambda n: (lvl_rank[n["level"]], n["mastery"], -n["wrong"]))
    groups = {}
    for n in nodes:
        groups.setdefault(n["subject"], []).append(n)
    return {
        "ok": True,
        "groups": [{"subject": subj, "nodes": ns} for subj, ns in groups.items()],
        "covered": len(nodes),
        "mastered": sum(1 for n in nodes if n["level"] == "mastered"),
        "rehabbing": sum(1 for n in nodes if n["level"] == "understanding"),
        "due": sum(1 for n in nodes if n["due"]),
    }

@app.get("/api/ai/stats")
def ai_stats():
    """AI 出题质量看板：模型命中率、平均质量分、降级原因分布、错题复习规模。"""
    db = load_db()
    st = db.get("aiStats", {}) or {}
    gen = st.get("gen", 0) or 0
    n = st.get("qualityN", 0) or gen
    wb = db.get("wrongbook", {}) or {}
    allw = [w for arr in wb.values() for w in arr]
    return {"ok": True, "generated": gen, "aiHit": st.get("aiHit", 0) or 0,
            "fallback": st.get("fallback", 0) or 0,
            "hitRate": round(100 * (st.get("aiHit", 0) or 0) / gen, 1) if gen else 0,
            "avgQuality": round(st.get("qualitySum", 0.0) / n, 1) if n else 0,
            "byReason": st.get("byReason", {}) or {},
            "wrongCount": len(allw),
            "dueCount": sum(1 for w in allw if _due_review(w)),
            "evalSetSize": 105}


def _longest_common_substring(a, b):
    """两串最长公共连续子串长度（判断学生是否复述了笔记原文片段，避免叙述类误判）。"""
    if not a or not b:
        return 0
    a, b = a[:400], b[:400]
    best = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            if k > best:
                best = k
    return best



def _ai_norm_choice(ans):
    """从答案串中提取选项字母（兼容 'B' / 'b.' / '（B）' / '(B)' 等写法）。"""
    if not ans:
        return ""
    m = _re.fullmatch(r"[（(]?\s*([A-Da-d])\s*[）).、。]?", str(ans).strip())
    return m.group(1).upper() if m else ""


def _ai_quiz_quality(questions, note, content=""):
    """评分只用于统计，不能抵消任何一道题的结构或依据缺失。"""
    if not questions:
        return {"score": 0, "pass": False, "reasons": ["no_questions"],
                "struct": 0, "trace": 0, "choice": 0}
    reasons = []
    n = len(questions)
    if n < 2:
        reasons.append("too_few")
    if n > 6:
        reasons.append("too_many")
    src = content or (note.get("content") or "")
    stems = set()
    valid = trace = choice_n = 0
    for q in questions:
        if not isinstance(q, dict):
            continue
        stem = (q.get("stem") or "").strip()
        ans = (q.get("answer") or "").strip()
        ok = (len(stem) >= 8 and stem not in stems and ans and q.get("explanation")
              and q.get("type") in ("choice", "saq"))
        stems.add(stem)
        if q.get("type") == "choice":
            choice_n += 1
            opts = q.get("options") or []
            ok = (ok and len(opts) == 4 and _ai_norm_choice(ans)
                  and all(o.startswith(k + ". ") and o[3:].strip() for k, o in zip("ABCD", opts))
                  and len({o[3:].strip() for o in opts}) == 4)
        valid += bool(ok)
        trace += has_evidence(q, src)
    if valid != n:
        reasons.append("structure")
    if not choice_n:
        reasons.append("no_choice")
    if trace != n:
        reasons.append("off_note")
    score = round(100 * (0.45 * valid / n + 0.25 * min(n / 4, 1) + 0.30 * trace / n), 1)
    return {"score": score, "pass": not reasons, "reasons": reasons,
            "struct": round(valid / n, 2), "trace": round(trace / n, 2), "choice": choice_n}


def _sm2_update(w, quality):
    """简化 SM-2 间隔重复：答对拉长复习间隔并提升 ease，答错重置。
    quality: 0~5，>=3 视为通过。返回下次间隔天数。"""
    ease = float(w.get("ease", 2.5) or 2.5)
    ease = max(1.3, ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)))
    rep = int(w.get("repetitions", 0) or 0)
    if quality < 3:
        rep, interval = 0, 1
    else:
        rep += 1
        interval = 1 if rep == 1 else (6 if rep == 2
                    else max(1, round(float(w.get("interval", 1) or 1) * ease)))
    w["ease"] = round(ease, 2)
    w["repetitions"] = rep
    w["interval"] = interval
    w["nextReviewAt"] = (_date.today() + _td(days=interval)).isoformat()
    w["lastReview"] = _today()
    return interval


def _due_review(w):
    """错题是否到期该复习（无日期字段的旧数据视为到期）。"""
    d = w.get("nextReviewAt")
    if not d:
        return True
    try:
        return _dts.strptime(d, "%Y-%m-%d").date() <= _date.today()
    except Exception:
        return True


def _ai_grade_detail(q, ua):
    """简答题按「知识点得分点」拆解判分：部分给分 + 错因归类。
    得分点优先取结构化知识点表 _KP_TABLE，其次题面绑定 terms 与通用数学术语/符号/数值。"""
    ua = str(ua).strip()
    ref = q.get("answer") or ""
    mode = q.get("grade", "recite")
    if mode == "calc":
        expected, given = scalar(ref), scalar(ua)
        if expected is None or (given is None and ua):
            return {"correct": None, "score": None, "reason": "review",
                    "reasonText": "无法可靠比较这个算式，请对照参考答案自行核对。", "hit": [], "miss": []}
        correct = expected == given
        return {"correct": correct, "score": 100 if correct else 0,
                "reason": "ok" if correct else "wrong_value",
                "reasonText": "数值结论正确" if correct else "数值结论不符，请检查计算过程。",
                "hit": [], "miss": []}
    if ua and ua == ref.removeprefix("笔记原文：").strip():
        return {"correct": True, "score": 100, "reason": "ok",
                "reasonText": "与参考答案一致", "hit": [], "miss": []}
    if len(ua) < 6:
        return {"correct": False, "score": 0, "reason": "too_short",
                "reasonText": "答得太短，没有展开说明", "hit": [], "miss": []}
    row = _kp_match(q.get("kp", ""), ref)
    terms = [t for t in (q.get("terms") or [])]
    if row:
        terms += [t for t in row.get("terms", []) if t not in terms]
    auto = set(t for t in _MATH_TERMS if t in ref)
    for ch in "ξ∫lim±√∑∏λΔ∂":
        if ch in ref:
            auto.add(ch)
    for n in _re.findall(r"x\s*=\s*-?\d+", ref):
        auto.add(n)
    for t in auto:
        if t not in terms:
            terms.append(t)
    terms = [t for t in terms if t][:12]
    hit = [t for t in terms if t in ua]
    miss = [t for t in terms if t not in ua]
    ratio = (len(hit) / len(terms)) if terms else 0.0
    lcs = _longest_common_substring(ref, ua)
    if lcs >= 10:
        return {"correct": True, "score": 90, "reason": "ok",
                "reasonText": "复述到笔记关键句", "hit": hit, "miss": miss}
    passed = (ratio >= 0.30 or (bool(hit) and lcs >= 6)) if terms else lcs >= 8
    if passed:
        return {"correct": True, "score": (max(50, round(100 * ratio)) if terms else 75),
                "reason": "ok", "reasonText": "抓住关键得分点", "hit": hit, "miss": miss}
    reason, text = "missing_term", "漏掉关键得分点：" + "、".join(miss[:3])
    if ratio == 0:
        reason, text = "off_topic", "没答到知识点上，建议回看笔记原文"
    errs = (row or {}).get("errors", [])
    if errs:
        text += "；易错提醒：" + errs[0]
    return {"correct": False, "score": round(100 * ratio), "reason": reason,
            "reasonText": text, "hit": hit, "miss": miss}


# 判分原因 → 中文短标签（督学图谱 / 错题本统一展示）
_REASON_LABEL = {
    "ok": "已掌握", "too_short": "答得太简略", "wrong_choice": "概念混淆",
    "wrong_value": "数值算错", "missing_term": "漏得分点", "off_topic": "答非所问",
    "incomplete": "步骤不全", "review": "请自查",
}
_orig_ai_grade_detail = _ai_grade_detail

def _ai_grade_detail(q, ua):
    """在原判分基础上补中文错因标签，供督学图谱与错题本展示。"""
    r = _orig_ai_grade_detail(q, ua)
    r["errorTag"] = _REASON_LABEL.get(r.get("reason"), "待巩固")
    return r


def _ai_grade_saq(q, ua):
    """兼容旧调用，只返回明确判对的结果。"""
    return _ai_grade_detail(q, ua)["correct"] is True


# ---------- 真实账号：手机号 + 短信验证码登录 ----------
@app.post("/api/auth/code")
def auth_code(payload: dict = Body(...)):
    """发送登录验证码。真手机号即账号；未配置短信参数时为开发模式（验证码只进服务器日志）。"""
    db = load_db()
    db.setdefault("sms_codes", {})
    phone = _re.sub(r"\D", "", payload.get("phone", ""))
    if not _re.fullmatch(r"1[3-9]\d{9}", phone):
        return JSONResponse({"error": "手机号格式不对，请输 11 位手机号"}, status_code=400)
    now = time.time()
    rec = db["sms_codes"].get(phone) or {}
    if rec.get("exp", 0) > now and now - rec.get("last", 0) < 60:
        return JSONResponse({"error": "发送太频繁，60 秒后再试"}, status_code=429)
    code = "%06d" % random.randint(0, 999999)
    ok, info = _send_sms(phone, code)
    if not ok:
        return JSONResponse({"error": "短信发送失败：%s" % info}, status_code=502)
    db["sms_codes"][phone] = {"code": code, "exp": now + 300, "tries": 0, "last": now}
    save_db(db)
    return {"ok": True, "dev": info == "dev"}


@app.post("/api/auth/login")
def auth_login(response: Response, payload: dict = Body(...)):
    """验证码登录：手机号未注册过则自动创建账号（真账号体系）。"""
    db = load_db()
    phone = _re.sub(r"\D", "", payload.get("phone", ""))
    code = (payload.get("code") or "").strip()
    rec = db.get("sms_codes", {}).get(phone)
    if not rec or not code:
        return JSONResponse({"error": "请先获取验证码"}, status_code=400)
    if time.time() > rec.get("exp", 0):
        return JSONResponse({"error": "验证码已过期，请重新获取"}, status_code=400)
    if rec.get("tries", 0) >= 5:
        return JSONResponse({"error": "尝试次数过多，请重新获取验证码"}, status_code=400)
    if code != rec.get("code"):
        rec["tries"] = rec.get("tries", 0) + 1
        save_db(db)
        return JSONResponse({"error": "验证码不对"}, status_code=400)
    db["sms_codes"].pop(phone, None)
    db.setdefault("phones", {})
    uid = db["phones"].get(phone)
    is_new = False
    if not uid:
        # ★ 隐私：uid 用随机 opaque ID，不包含手机号；手机号只存在 phones 映射里(服务端)
        uid = "p" + uuid.uuid4().hex[:12]
        is_new = True
        db["users"][uid] = {"nickName": "新同学", "balance": 0.0,
                            "points": 20, "owned": [], "withdraws": [],
                            "blocked": [], "phone": phone}
        db["phones"][phone] = uid
    else:
        db["users"].setdefault(uid, {})["phone"] = phone
    save_db(db)
    identity.issue(response,uid)
    return {"ok": True, "uid": uid, "nickName": db["users"][uid]["nickName"], "isNew": is_new}


@app.post("/api/auth/bind")
def auth_bind(payload: dict = Body(...)):
    """把本机旧账号（未登录前用的）绑定到手机号，历史数据不丢。"""
    db = load_db()
    uid = payload.get("uid", "")
    phone = _re.sub(r"\D", "", payload.get("phone", ""))
    code = (payload.get("code") or "").strip()
    if not uid or not _re.fullmatch(r"1[3-9]\d{9}", phone):
        return JSONResponse({"error": "参数不对"}, status_code=400)
    rec = db.get("sms_codes", {}).get(phone)
    if not rec or code != rec.get("code") or time.time() > rec.get("exp", 0):
        return JSONResponse({"error": "验证码不对或已过期"}, status_code=400)
    existing = db.get("phones", {}).get(phone)
    if existing and existing != uid:
        # 先不消费验证码：前端可改走「登录该手机号已有账号」
        return JSONResponse({"error": "该手机号已绑定其他账号"}, status_code=409)
    db["sms_codes"].pop(phone, None)
    db.setdefault("phones", {})[phone] = uid
    get_user(db, uid)["phone"] = phone
    save_db(db)
    return {"ok": True}


# ---------- 账号 + 密码登录（0 元、0 门槛，无需短信/第三方） ----------
import hashlib as _hashlib


def _pwd_hash(pwd, salt):
    """PBKDF2-SHA256，6 万轮迭代，数据库里不存明文密码。"""
    return _hashlib.pbkdf2_hmac("sha256", pwd.encode("utf-8"),
                                salt.encode("utf-8"), 60000).hex()


def _acc_key(name):
    return (name or "").strip().lower()


@app.post("/api/auth/register")
def auth_register(response: Response, payload: dict = Body(...)):
    """昵称+密码注册。返回的恢复码只在创建时展示一次，忘记密码时用它重置。"""
    db = load_db()
    db.setdefault("accounts", {})
    name = (payload.get("name") or "").strip()
    pwd = payload.get("pwd") or ""
    if not _re.fullmatch(r"[\w\u4e00-\u9fa5]{2,16}", name):
        return JSONResponse({"error": "昵称 2-16 字，支持中文/字母/数字/下划线"}, status_code=400)
    if len(pwd) < 6 or len(pwd) > 32:
        return JSONResponse({"error": "密码 6-32 位"}, status_code=400)
    k = _acc_key(name)
    if k in db["accounts"]:
        return JSONResponse({"error": "这个昵称已经被人用了，换一个吧"}, status_code=409)
    salt = uuid.uuid4().hex
    rec = uuid.uuid4().hex[:8].upper()
    uid = "p" + uuid.uuid4().hex[:12]
    db["accounts"][k] = {"name": name, "uid": uid, "salt": salt,
                         "pwd": _pwd_hash(pwd, salt), "rec": rec,
                         "fails": 0, "lock": 0, "ctime": time.time()}
    db["users"][uid] = {"nickName": name, "balance": 0.0, "points": 20,
                        "owned": [], "withdraws": [], "blocked": []}
    save_db(db)
    identity.issue(response,uid)
    return {"ok": True, "uid": uid, "nickName": name, "recover": rec}


@app.post("/api/auth/pwd")
def auth_pwd(response: Response, payload: dict = Body(...)):
    """昵称+密码登录。连续错 5 次锁 10 分钟，防暴力试密码。"""
    db = load_db()
    name = (payload.get("name") or "").strip()
    pwd = payload.get("pwd") or ""
    a = db.get("accounts", {}).get(_acc_key(name))
    if not a:
        return JSONResponse({"error": "账号不存在，请点「注册」创建"}, status_code=404)
    now = time.time()
    if a.get("lock", 0) > now:
        return JSONResponse({"error": "密码错太多次，%d 分钟后再来"
                            % max(1, int((a["lock"] - now) / 60) + 1)}, status_code=429)
    if _pwd_hash(pwd, a["salt"]) != a["pwd"]:
        a["fails"] = a.get("fails", 0) + 1
        if a["fails"] >= 5:
            a["fails"] = 0
            a["lock"] = now + 600
            save_db(db)
            return JSONResponse({"error": "连错 5 次，账号锁定 10 分钟"}, status_code=429)
        save_db(db)
        return JSONResponse({"error": "密码不对，还能试 %d 次" % (5 - a["fails"])}, status_code=400)
    a["fails"] = 0
    a["lock"] = 0
    save_db(db)
    identity.issue(response,a["uid"])
    return {"ok": True, "uid": a["uid"], "nickName": a["name"]}


@app.post("/api/auth/reset")
def auth_reset(payload: dict = Body(...)):
    """忘记密码的兜底：昵称 + 恢复码 + 新密码。"""
    db = load_db()
    name = (payload.get("name") or "").strip()
    rec = (payload.get("rec") or "").strip().upper()
    pwd = payload.get("pwd") or ""
    a = db.get("accounts", {}).get(_acc_key(name))
    if not a or not rec or rec != a.get("rec", ""):
        return JSONResponse({"error": "昵称或恢复码不对"}, status_code=400)
    if len(pwd) < 6 or len(pwd) > 32:
        return JSONResponse({"error": "新密码 6-32 位"}, status_code=400)
    a["salt"] = uuid.uuid4().hex
    a["pwd"] = _pwd_hash(pwd, a["salt"])
    a["fails"] = 0
    a["lock"] = 0
    with storage.sql(True) as c:
        storage.write(c,db)
        c.execute('delete from sessions where uid=?',(a['uid'],))
        c.execute('delete from grants where uid=?',(a['uid'],))
    return {"ok": True}


@app.post("/api/auth/merge")
def auth_merge(payload: dict = Body(...)):
    """把登录前本机旧账号的数据并入新账号：已购笔记/积分/余额/上架笔记全保留。"""
    db = load_db()
    old = (payload.get("old") or "").strip()
    new = (payload.get("new") or "").strip()
    if not old or not new or old == new:
        return JSONResponse({"error": "参数不对"}, status_code=400)
    is_owner_old = (old == OWNER_UID)   # 管理员本人的旧数据允许并入新账号，但保留管理员身份记录
    o = db["users"].get(old)
    if not o:
        return {"ok": True, "moved": 0}
    n = get_user(db, new)
    moved = 0
    for nid in o.get("owned", []):
        if nid not in n["owned"]:
            n["owned"].append(nid)
            moved += 1
    n["points"] = max(n.get("points", 0), o.get("points", 0))
    n["balance"] = round(n.get("balance", 0) + o.get("balance", 0), 2)
    for nt in db.get("notes", []):
        if nt.get("authorUid") == old:
            nt["authorUid"] = new
            nt["author"] = n["nickName"]
    if not is_owner_old:
        db["users"].pop(old, None)
    save_db(db)
    return {"ok": True, "moved": moved, "nickName": n["nickName"]}


# ============ 铜板商城（照抄百词斩铜板兑换）============
# 百词斩官方文创实物商品（照抄真实商品名/到手价；1000铜板抵1元）
# 支付环节为模拟：仅扣虚拟铜板，不发生真实交易
_SHOP_GOODS = {
    "diandianjiao": {
        "name": "免手撕滚轮点点胶",
        "cost": 5900,
        "img": "/up/bbeab3687a994f3e.png"
    },
    "indexsticker": {
        "name": "索引贴（马卡龙色）",
        "cost": 900,
        "img": "/up/c822aefb092c428e.png"
    },
    "marker": {
        "name": "双头记号笔（马卡龙/复古）",
        "cost": 14900,
        "img": "/up/4e0ae9c30069455d.png"
    },
    "cornell": {
        "name": "康奈尔笔记本（三色装）",
        "cost": 14800,
        "img": "/up/cfa6cfa3b79444c9.png"
    },
    "pen_static": {
        "name": "按动静音中性笔（ST笔尖）",
        "cost": 5000,
        "img": "/up/28d18caa15e24b0b.png"
    },
    "timer": {
        "name": "多功能静音计时器",
        "cost": 31600,
        "img": "/up/66c5d65a16084a24.png"
    },
    "pen_spin": {
        "name": "双头转转笔（速干中性笔）",
        "cost": 9800,
        "img": "/up/26f4447488b341b8.jpg"
    },
    "index_candy": {
        "name": "5色糖果哑光索引贴（100枚）",
        "cost": 5900,
        "img": "/up/198eaa31bd024865.jpg"
    },
    "sticky": {
        "name": "便利贴（120张可撕）",
        "cost": 3500,
        "img": "/up/313be39712104163.jpg"
    },
    "oops": {
        "name": "oops! 纠错本（B5平铺）",
        "cost": 9900,
        "img": "/up/24e812632f484e61.jpg"
    },
    "wordgame": {
        "name": "英语单词拼词字母棋",
        "cost": 27900,
        "img": "/up/85a3ec00ac9d4b19.jpg"
    },
    "case_silicone": {
        "name": "单词机官方硅胶保护壳",
        "cost": 39000,
        "img": "/up/e28f2dee83154a40.png"
    },
    "case_bag": {
        "name": "单词机收纳保护套装",
        "cost": 15000,
        "img": "/up/9849ae83e9284255.png"
    }
}
@app.get('/api/shop/goods')
def shop_goods():return {'goods':[dict(g,id=k) for k,g in _SHOP_GOODS.items()]}

@app.get('/api/shop/orders')
def shop_orders(request:Request):
    return {'orders':load_db()['users'][request.state.uid].get('orders',[])}

@app.post('/api/shop/redeem')
def shop_redeem(payload:dict):
    db=load_db();u=db['users'][payload['uid']];g=_SHOP_GOODS.get(payload.get('goodsId'))
    coins=payload.get('coinUse',0);nonce=payload.get('requestId','')
    if not g or not nonce or type(coins)!=int:raise HTTPException(400,'请确认兑换信息')
    orders=u.setdefault('orders',[])
    for item in orders:
        if item.get('requestId')==nonce:return item
    if not 0<=coins<=min(u['points'],g['cost']*4//10):raise HTTPException(400,'铜板不足或超过抵扣上限')
    cents=(g['cost']-coins+5)//10
    if round(u['balance']*100)<cents:raise HTTPException(400,'模拟余额不足')
    u['points']-=coins;u['balance']=round(u['balance']-cents/100,2)
    order=dict(orderId=_uid(),name=g['name'],ts=_now(),status='待收货',coinUsed=coins,balPaid=cents/100,requestId=nonce)
    orders.insert(0,order);save_db(db);return order

@app.post('/api/shop/receive')
def receive(payload:dict):
    db=load_db()
    for item in db['users'][payload['uid']].get('orders',[]):
        if item['orderId']==payload.get('orderId'):
            item['status']='已收货';save_db(db);return {'ok':True}
    raise HTTPException(404,'未找到订单')



# ============ 督学每日任务领铜板（照抄百词斩任务中心）============
_TUTOR_TASKS = [
    {"id": "daily_login",  "name": "每日签到",     "desc": "今天来督学露个脸",     "reward": 10},
    {"id": "plan_checkin", "name": "完成计划打卡", "desc": "勾掉一个今日学习计划", "reward": 15},
    {"id": "quiz_done",    "name": "完成一次闯关", "desc": "用笔记闯一关",         "reward": 15},
    {"id": "wrong_review", "name": "重练错题",     "desc": "把错题本再过一遍",     "reward": 15},
    {"id": "streak3",      "name": "连续打卡3天",  "desc": "坚持三天不断更",       "reward": 30},
]
_TUTOR_TASK_IDS = {t["id"]: t for t in _TUTOR_TASKS}


def _tutor_streak_days(user):
    """从 dailyTasks 记录里算当前连续签到天数（含今天）。"""
    recs = (user.get("dailyTasks") or {}).get("checkinDates", [])
    if not recs:
        return 0
    dset = set(recs)
    today = _date.today()
    streak = 0
    cur = today
    while cur.isoformat() in dset:
        streak += 1
        cur = cur - _td(days=1)
    return streak


@app.get("/api/ai/tutor/tasks")
def tutor_tasks(uid: str = ""):
    """督学每日任务状态：每个任务今天是否可领、是否已领。"""
    db = load_db()
    if not uid or uid not in db.get("users", {}):
        return JSONResponse({"error": "请先登录"}, status_code=401)
    user = get_user(db, uid)
    today = _date.today().isoformat()
    dt = user.setdefault("dailyTasks", {})
    claimed = dt.setdefault("claimed", {})   # {date: [taskId,...]}
    done_today = claimed.get(today, [])
    streak = _tutor_streak_days(user)
    out = []
    for t in _TUTOR_TASKS:
        got = t["id"] in done_today
        progress = None
        if t["id"] == "streak3":
            progress = min(streak, 3)
        out.append({**t, "claimed": got, "progress": progress})
    return {"ok": True, "tasks": out, "streak": streak,
            "points": int(user.get("points", 0) or 0)}


@app.post("/api/ai/tutor/claim")
def tutor_claim(payload: dict = Body(...)):
    """领取督学任务铜板：按 日期+任务id 防重复。"""
    db = load_db()
    uid = payload.get("uid", "")
    tid = payload.get("taskId", "")
    if not uid or uid not in db.get("users", {}):
        return JSONResponse({"error": "请先登录"}, status_code=401)
    t = _TUTOR_TASK_IDS.get(tid)
    if not t:
        return JSONResponse({"error": "任务不存在"}, status_code=404)
    user = get_user(db, uid)
    today = _date.today().isoformat()
    dt = user.setdefault("dailyTasks", {})
    claimed = dt.setdefault("claimed", {})
    done_today = claimed.setdefault(today, [])
    if tid in done_today:
        return {"ok": False, "error": "今天已经领过啦，明天再来", "points": int(user.get("points", 0) or 0)}
    if tid == "streak3" and _tutor_streak_days(user) < 3:
        return {"ok": False, "error": "还没连续打卡3天，继续加油",
                "points": int(user.get("points", 0) or 0)}
    reward = t["reward"]
    user["points"] = int(user.get("points", 0) or 0) + reward
    done_today.append(tid)
    if tid == "daily_login":
        dates = dt.setdefault("checkinDates", [])
        if today not in dates:
            dates.append(today)
    save_db(db)
    return {"ok": True, "task": t["name"], "reward": reward,
            "points": user["points"], "streak": _tutor_streak_days(user)}

from . import learning, practice, link
for module in (learning,practice,link):app.include_router(module.router)
