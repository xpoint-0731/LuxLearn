"""原版 JSON 数据的读写，保持字段兼容。"""
import json
import os
import shutil
import threading

from .config import DATA_FILE

_lock = threading.Lock()

def _seed():
    return {
        "notes": [],   # 平台只展示真人发布的笔记，不预置任何示例数据
        "users": {},   # uid -> {nickName, balance, points, owned[], withdraws[], blocked[]}
        "swaps": [],   # {id, fromUid, fromNick, fromNote, fromTitle, toNote, toTitle, toUid, toAuthor, status, time}
        "transactions": [],  # 交易记录：{id,type,aUid,aNick,bUid,bNick,noteId,noteTitle,otherTitle,amount,fee,income,status,createTime,payTime,doneTime}
        "plans": [],    # AI督学学习计划：{id,uid,nick,noteId,noteTitle,subject,steps[],goal,deadline,checkins[],status,createTime,doneTime}
        "quizzes": [],  # 笔记驱动抽查题集：{id,uid,noteId,noteTitle,subject,ts,questions:[{id,type,stem,options[],answer,kp,explanation}]}
        "wrongbook": {},  # 错题本：uid -> [{qid,type,stem,options,answer,explanation,kp,noteTitle,wrong,ts,last}]
        "msgs": [],    # {id, fromUid, fromNick, toUid, toNick, noteId, text, ts, read}
        "reports": [], # 举报记录
        "accounts": {},  # 昵称(小写) -> {name,uid,salt,pwd,rec,fails,lock,ctime}
        "groups": [],  # 跨校备考小组：{id,name,subject,desc,members:[uid],checkins:{uid:[YYYY-MM-DD]},createdBy,createTime}
    }


def _group_seeds():
    """平台预置的跨校备考小组（社交功能需要初始氛围，与『不预置笔记』原则不同）。"""
    return [
        {"id": "grp_math", "name": "高数期末冲刺营", "subject": "数学",
         "desc": "一起刷历年真题，互相讲题，期末绝不挂科 📐", "members": [], "checkins": {},
         "createdBy": "system", "createTime": "2026-10-01"},
        {"id": "grp_eng", "name": "四级上岸互助组", "subject": "英语",
         "desc": "每日打卡背单词，作文互改，四级一次过 🔤", "members": [], "checkins": {},
         "createdBy": "system", "createTime": "2026-10-01"},
        {"id": "grp_ky", "name": "考研数学备战团", "subject": "数学",
         "desc": "考研数学每日一题，进度同步，互相卷 💪", "members": [], "checkins": {},
         "createdBy": "system", "createTime": "2026-10-01"},
        {"id": "grp_cs", "name": "C语言/408 学习团", "subject": "计算机",
         "desc": "实验报告、算法题一起啃，代码互相 review 💻", "members": [], "checkins": {},
         "createdBy": "system", "createTime": "2026-10-01"},
    ]



def load_db():
    with _lock:
        if not os.path.exists(DATA_FILE):
            return _seed()
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                db = json.load(f)
            db.setdefault("msgs", [])
            db.setdefault("swaps", [])
            db.setdefault("reports", [])
            db.setdefault("transactions", [])
            db.setdefault("plans", [])
            db.setdefault("quizzes", [])
            db.setdefault("wrongbook", {})
            # AI 出题质量统计：量化模型贡献，命中率低于阈值时自动降级到笔记题库
            db.setdefault("aiStats", {"gen": 0, "aiHit": 0, "fallback": 0,
                                      "qualitySum": 0.0, "byReason": {}})
            db.setdefault("phones", {})
            db.setdefault("sms_codes", {})
            db.setdefault("accounts", {})
            if "groups" not in db:
                db["groups"] = _group_seeds()
            return db
        except Exception:
            return _seed()


def save_db(db):
    """原子写入 + 自动备份：先写临时文件再 rename，避免写入中途崩溃损坏数据库；
    每次保存前保留一份 .bak，便于极端情况下恢复。"""
    with _lock:
        tmp = DATA_FILE + ".tmp"
        try:
            if os.path.exists(DATA_FILE):
                shutil.copy2(DATA_FILE, DATA_FILE + ".bak")
        except Exception:
            pass
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=1)
        os.replace(tmp, DATA_FILE)
