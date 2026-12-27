"""SQLite 行存储。旧数据只从显式指定的文件导入。"""

import json, sqlite3, hashlib, sys, secrets
from pathlib import Path
from contextlib import contextmanager
from fastapi import HTTPException
from .config import STORAGE_DIR

DB = STORAGE_DIR / "luxlearn.sqlite3"
SCHEMA = """
CREATE TABLE IF NOT EXISTS records(bucket TEXT,k TEXT,ord INTEGER,value TEXT,PRIMARY KEY(bucket,k));
CREATE TABLE IF NOT EXISTS types(bucket TEXT PRIMARY KEY,kind TEXT);
CREATE TABLE IF NOT EXISTS state(rev INTEGER); INSERT INTO state SELECT 0 WHERE NOT EXISTS(SELECT 1 FROM state);
CREATE TABLE IF NOT EXISTS imports(digest TEXT PRIMARY KEY, report TEXT);
CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid TEXT,expires REAL);
CREATE TABLE IF NOT EXISTS upload_owners(name TEXT PRIMARY KEY,uid TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS grants(hash TEXT PRIMARY KEY,uid TEXT,scope TEXT,expires REAL);
CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, owner TEXT, version INTEGER, data TEXT);
CREATE INDEX IF NOT EXISTS owner_docs ON docs(owner);
CREATE TABLE IF NOT EXISTS versions(doc TEXT,v INTEGER,data TEXT,PRIMARY KEY(doc,v));
CREATE TABLE IF NOT EXISTS deliveries(uid TEXT,note TEXT,doc TEXT,PRIMARY KEY(uid,note));
CREATE TABLE IF NOT EXISTS papers(id TEXT PRIMARY KEY,owner TEXT,doc TEXT,v INTEGER,questions TEXT,result TEXT);
CREATE TABLE IF NOT EXISTS grading(pid TEXT PRIMARY KEY,ticket TEXT,expires REAL);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,owner TEXT,doc TEXT,kp TEXT,correct INTEGER,detail TEXT,ts REAL);
CREATE INDEX IF NOT EXISTS history ON attempts(owner,doc,kp,id);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,owner TEXT,mid TEXT,day TEXT,title TEXT,done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY,ts REAL,model TEXT,status TEXT,elapsed INTEGER,tin INTEGER,tout INTEGER,fee INTEGER);
"""


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def init():
    c = sqlite3.connect(DB, timeout=15)
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
    finally:
        c.close()


@contextmanager
def sql(write=False):
    c = sqlite3.connect(DB, timeout=15, isolation_level=None)
    c.row_factory = sqlite3.Row
    try:
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield c
        c.commit()
    finally:
        c.close()


def _seed():
    return {
        "notes": [],  # 平台只展示真人发布的笔记，不预置任何示例数据
        "users": {},  # uid -> {nickName, balance, points, owned[], withdraws[], blocked[]}
        "swaps": [],  # {id, fromUid, fromNick, fromNote, fromTitle, toNote, toTitle, toUid, toAuthor, status, time}
        "transactions": [],  # 交易记录：{id,type,aUid,aNick,bUid,bNick,noteId,noteTitle,otherTitle,amount,fee,income,status,createTime,payTime,doneTime}
        "plans": [],  # AI督学学习计划：{id,uid,nick,noteId,noteTitle,subject,steps[],goal,deadline,checkins[],status,createTime,doneTime}
        "quizzes": [],  # 笔记驱动抽查题集：{id,uid,noteId,noteTitle,subject,ts,questions:[{id,type,stem,options[],answer,kp,explanation}]}
        "wrongbook": {},  # 错题本：uid -> [{qid,type,stem,options,answer,explanation,kp,noteTitle,wrong,ts,last}]
        "msgs": [],  # {id, fromUid, fromNick, toUid, toNick, noteId, text, ts, read}
        "reports": [],  # 举报记录
        "accounts": {},  # 昵称(小写) -> {name,uid,salt,pwd,rec,fails,lock,ctime}
        "groups": [],  # 跨校备考小组：{id,name,subject,desc,members:[uid],checkins:{uid:[YYYY-MM-DD]},createdBy,createTime}
    }


def _group_seeds():
    """平台预置的跨校备考小组（社交功能需要初始氛围，与『不预置笔记』原则不同）。"""
    return [
        {
            "id": "grp_math",
            "name": "高数期末冲刺营",
            "subject": "数学",
            "desc": "一起刷历年真题，互相讲题，期末绝不挂科 📐",
            "members": [],
            "checkins": {},
            "createdBy": "system",
            "createTime": "2026-10-01",
        },
        {
            "id": "grp_eng",
            "name": "四级上岸互助组",
            "subject": "英语",
            "desc": "每日打卡背单词，作文互改，四级一次过 🔤",
            "members": [],
            "checkins": {},
            "createdBy": "system",
            "createTime": "2026-10-01",
        },
        {
            "id": "grp_ky",
            "name": "考研数学备战团",
            "subject": "数学",
            "desc": "考研数学每日一题，进度同步，互相卷 💪",
            "members": [],
            "checkins": {},
            "createdBy": "system",
            "createTime": "2026-10-01",
        },
        {
            "id": "grp_cs",
            "name": "C语言/408 学习团",
            "subject": "计算机",
            "desc": "实验报告、算法题一起啃，代码互相 review 💻",
            "members": [],
            "checkins": {},
            "createdBy": "system",
            "createTime": "2026-10-01",
        },
    ]


class Snapshot(dict):
    pass


def read(c):
    db = Snapshot(_seed())
    db.rev = c.execute("select rev from state").fetchone()[0]
    db.update(
        phones={},
        sms_codes={},
        aiStats={
            "gen": 0,
            "aiHit": 0,
            "fallback": 0,
            "qualitySum": 0.0,
            "byReason": {},
        },
        groups=_group_seeds(),
    )
    kinds = dict(c.execute("select * from types"))
    for b, kind in kinds.items():
        db[b] = [] if kind == "list" else {}
    for b, k, v in c.execute("select bucket,k,value from records order by bucket,ord"):
        if kinds[b] == "list":
            db[b].append(json.loads(v))
        elif kinds[b] == "dict":
            db[b][k] = json.loads(v)
        else:
            db[b] = json.loads(v)
    return db


def load_db():
    with sql() as c:
        return read(c)


def write(c, db):
    if not c.execute("update state set rev=rev+1 where rev=?", (db.rev,)).rowcount:
        raise HTTPException(409, "数据已更新，请刷新后重试")
    for b, obj in db.items():
        kind = type(obj).__name__
        rows = (
            obj.items()
            if kind == "dict"
            else enumerate(obj)
            if kind == "list"
            else [("value", obj)]
        )
        old = {
            k: (i, v)
            for k, i, v in c.execute(
                "select k,ord,value from records where bucket=?", (b,)
            )
        }
        c.execute("insert or ignore into types values(?,?)", (b, kind))
        seen = set()
        for i, (k, v) in enumerate(rows):
            key = (
                str(v.get("id", k))
                if kind == "list" and isinstance(v, dict)
                else str(k)
            )
            if key in seen:
                raise HTTPException(409, "重复记录 " + b)
            seen.add(key)
            raw = dump(v)
            if old.pop(key, None) != (i, raw):
                c.execute(
                    "insert or replace into records values(?,?,?,?)", (b, key, i, raw)
                )
        c.executemany(
            "delete from records where bucket=? and k=?", [(b, k) for k in old]
        )
    for uid, u in db["users"].items():
        for nid in u.get("owned", []):
            pack = db.get("packages", {}).get(nid)
            if (
                not pack
                or c.execute(
                    "select 1 from deliveries where uid=? and note=?", (uid, nid)
                ).fetchone()
            ):
                continue
            row = c.execute(
                "select data from versions where doc=? and v=?",
                (pack["doc"], pack["v"]),
            ).fetchone()
            if not row:
                raise HTTPException(409, "交付版本不存在")
            source = json.loads(row[0])
            d = {k: v for k, v in source.items() if k in SHARE}
            d.update(
                id=secrets.token_hex(12),
                origin=nid,
                version=1,
                favorite=False,
                position=0,
            )
            store_doc(c, uid, d)
            c.execute("insert into deliveries values(?,?,?)", (uid, nid, d["id"]))


SHARE = (
    "title",
    "subject",
    "grade",
    "chapter",
    "tags",
    "sources",
    "points",
    "summary",
    "pdf",
    "supplement",
    "practice",
    "type",
)


def save_db(db):
    with sql(True) as c:
        write(c, db)


def store_doc(c, uid, d):
    raw = dump(d)
    v = d["version"]
    mid = d["id"]
    if v == 1:
        c.execute("insert into docs values(?,?,?,?)", (mid, uid, v, raw))
    elif not c.execute(
        "update docs set version=?,data=? where id=? and owner=? and version=?",
        (v, raw, mid, uid, v - 1),
    ).rowcount:
        raise HTTPException(409, "资料已被修改，请重新打开")
    c.execute("insert into versions values(?,?,?)", (mid, v, raw))


def migrate(path):
    from .learning import document

    raw = Path(path).read_bytes()
    sig = hashlib.sha256(raw).hexdigest()
    source = json.loads(raw.decode("utf-8-sig"))
    init()
    with sql(True) as c:
        done = c.execute("select report from imports where digest=?", (sig,)).fetchone()
        if done:
            return {"alreadyImported": True, "counts": json.loads(done[0])}
        if c.execute("select 1 from records union all select 1 from docs").fetchone():
            raise ValueError("请设置新的空 LUX_STORAGE_DIR，避免覆盖已有数据")
        db = read(c)
        db.update(source)
        for m in db.pop("materials", []):
            d = document(m["title"], m.get("content", ""), m)
            d["id"] = m["id"]
            d["images"] = m.get("images", [])
            d["legacy"] = m
            store_doc(c, m["uid"], d)
        write(c, db)
        check = read(c)
        report = {}
        for k, v in source.items():
            if k == "materials":
                after = c.execute("select count(*) from docs").fetchone()[0]
            else:
                if check[k] != v:
                    raise ValueError("校验失败 " + k)
                after = len(check[k]) if isinstance(v, (dict, list)) else 1
            before = len(v) if isinstance(v, (dict, list)) else 1
            if before != after:
                raise ValueError("数量不一致 " + k)
            report[k] = [before, after]
        c.execute("insert into imports values(?,?)", (sig, dump(report)))
        return report


if __name__ == "__main__":
    print(dump(migrate(sys.argv[1])))
