"""Local-only classroom sandbox. Never imported by the production startup path."""

import argparse
import os
from pathlib import Path
import re
import secrets
import time

ROOT = Path(__file__).resolve().parent
NAMES = ("小满同学", "林间学长", "星野同学")

# owner, price (zero = swap), subject, title, source, worked example, common mistake
PACKS = [
    (
        1,
        6.8,
        "数学",
        "导数实战：从瞬时速度到切线方程",
        """导数定义：瞬时变化率是平均变化率的极限。计算差商时先保持增量非零，再令其趋于零。
幂函数求导：对正整数 n，x^n 的导数为 n x^(n−1)，常数项导数为零。
乘积法则：对可导函数 u 和 v，(uv)′=u′v+uv′。每次只对一个因子求导，两项相加。
连续性：可导必连续，若分段函数在连接点可导，应先核对两侧极限与函数值，再比较斜率。
绝对值的折点：|x−a| 在 a 处左右导数为 −1 和 1，连续却不可导。""",
        "位移 $s(t)=3t^2+2$。从第 2 秒到第 3 秒的平均速度是 (29−14)/1=15；第 2 秒末的瞬时速度则是 $s'(2)=6×2=12$。切线经过 (2,14)，方程为 $y=12t-10$。",
        "把某段时间的平均速度当成端点瞬时速度。试着把时间间隔减半，比较两次结果。",
    ),
    (
        2,
        4.5,
        "经济",
        "电商漏斗：流量上涨，成交为何下降",
        """访客转化率：在相同统计周期内，用去重支付买家数除以去重访客数，结果乘 100%。
客单价：统一按实付总额除以支付买家数，和每笔订单均价分开计算。
漏斗拆解：按访客、加购、支付三个环节分别对人数去重，只在同一批用户中相乘。
店铺有 800 名访客，40 人付款，支付转化率是百分之几？答案：5
实付总额 3600 元，共 45 位买家，客单价是多少元？答案：80
同批 200 人加购，60 人支付，加购到支付转化率是百分之几？答案：30""",
        "上周 1000 人访问、60 人买；本周 1500 人访问、60 人买。转化率从 6% 降到 4%，下降 2 个百分点。若客单价不变，成交额没有增长。",
        "百分点与相对降幅不同。上例相对降幅是 (6−4)/6，约为 33.3%。",
    ),
    (
        0,
        0,
        "管理",
        "库存决策：何时补货才不缺货",
        """再订货点：需求稳定、交期固定时，补货阈值等于日均需求乘到货天数再加安全库存。
库存位置：在手量加在途量，再减去已承诺但尚未满足的需求。
安全库存：额外保留的缓冲量，用来应对需求或交期的波动。
日销 12 件，交期 4 天，安全库存 8 件，再订货点是多少件？答案：56
在手 50 件，在途 20 件，欠交 5 件，库存位置是多少件？答案：65""",
        "每天售出 20 件，供应商 3 天送达，留 10 件缓冲。再订货点为 70 件，库存位置从 71 降到 70 时下单。",
        "阈值决定何时买，不决定一次买多少。先核实是否有在途订单。",
    ),
    (
        2,
        0,
        "数学",
        "统计入门：离群值如何改变平均数",
        """算术平均数：总和除以观测数。任一观测值增大，均值也随之增大。
中位数：先排序，奇数个数据取正中间一个，偶数个取中间两项的平均数。
极差：最大观测减最小观测，易被极端值左右。
样本 2、3、4、5、36 的均值是多少？答案：10
样本 9、1、3、5 排序后的中位数是多少？答案：4
样本 3、7、8、14 的极差是多少？答案：11""",
        "订单金额 10、12、14、16、98 元，均值 30，中位数 14。若最后一单改为 198，均值变成 50，中位数仍为 14。",
        "描述典型订单时看中位数，估算总收入时用均值乘订单数。",
    ),
    (
        1,
        0,
        "数学",
        "分段函数：接得上就有导数吗",
        """连续与可导：函数在一点可导必须先连续，连续却不保证可导。
绝对值拆分：把 |x−a| 在 a 的左边改写为 a−x，右边改写为 x−a。
单侧导数：两侧差商必须收敛到同一个有限值，才有通常意义下的导数。""",
        "若 x<1 时取 $x^2$，否则取 $mx+b$。连续要求 m+b=1，斜率一致要求 m=2，所以 b=−1。",
        "不要只把两段各自求导后令导数相等，还要检查函数在连接点是否连续。",
    ),
    (
        0,
        3.2,
        "经济",
        "店铺保本线：优惠券到底能发多少",
        """单位贡献：每件实收售价减去每件变动成本，先用于覆盖固定成本。
保本销量：固定成本除以单位贡献，贡献必须为正，不整除时按整件向上取整。
利润：销量乘单位贡献，再减固定成本。
每件实收 50 元，变动成本 32 元，单位贡献是多少元？答案：18
固定成本 900 元，单位贡献 15 元，保本需卖几件？答案：60
卖出 90 件，单位贡献 12 元，固定成本 800 元，利润是多少元？答案：280""",
        "售价 40，变动成本 25，固定成本 900。发 5 元券后单位贡献从 15 降到 10，保本量从 60 件升到 90 件。",
        "折扣应从每件实收中扣减；若平台承担部分券额，只扣商家承担的部分。",
    ),
]


def seed(password):
    from backend import storage, learning
    from backend.app import _pwd_hash, _acc_key, _today

    storage.init()
    with storage.sql(True) as c:
        if c.execute("select 1 from imports where digest='demo-v051'").fetchone():
            return False
        for t in (
            "records",
            "docs",
            "sessions",
            "imports",
            "versions",
            "attempts",
            "papers",
            "deliveries",
            "tasks",
            "grants",
            "types",
        ):
            if c.execute(f"select 1 from {t} limit 1").fetchone():
                raise RuntimeError("目标不是新的演示库，已停止，未覆盖已有内容。")
        db = storage.read(c)
        ids = []
        for name in NAMES:
            uid = "p" + secrets.token_hex(6)
            ids.append(uid)
            salt = secrets.token_hex(16)
            db["accounts"][_acc_key(name)] = dict(
                name=name,
                uid=uid,
                salt=salt,
                pwd=_pwd_hash(password, salt),
                rec=secrets.token_hex(4).upper(),
                fails=0,
                lock=0,
                ctime=time.time(),
            )
            db["users"][uid] = dict(
                nickName=name,
                balance=100.0,
                points=12000,
                owned=[],
                withdraws=[],
                blocked=[],
            )
            d = learning.document(
                "我的导数复习卡 · 可编辑",
                learning.SAMPLE,
                dict(
                    grade="大一",
                    chapter="第二章",
                    subject="高等数学",
                    tags="导数 · 极限 · 可发布",
                ),
            )
            demo = learning.fetch(uid, "demo")
            d.update(
                summary=demo["summary"],
                practice=demo["practice"],
                points=demo["points"],
                favorite=True,
            )
            storage.store_doc(c, uid, d)
        for i, (owner, price, subject, title, body, worked, trap) in enumerate(PACKS):
            uid = ids[owner]
            nid = f"classroom{i + 1}"
            lines = body.splitlines()
            intro = " · ".join(x.split("：")[0] for x in lines[:3])
            d = learning.document(
                title,
                body,
                dict(subject=subject, grade="大一", tags=intro, chapter="专题训练"),
            )
            d.update(
                practice=worked,
                summary="## 解题路线\n\n"
                + "\n\n".join(
                    f"**{j + 1}.** {line}"
                    for j, line in enumerate(lines)
                    if "答案：" not in line
                )
                + "\n\n### 易错提醒\n"
                + trap,
                description=intro,
            )
            for j, k in enumerate(d["points"][1:]):
                k["parent"] = "ks1"
                if "答案：" in k["quote"]:
                    k["name"] = f"应用题 {j - 1}"
            storage.store_doc(c, uid, d)
            db["notes"].append(
                dict(
                    id=nid,
                    title=title,
                    subject=subject,
                    grade="大一",
                    type="sell" if price else "swap",
                    price=price,
                    author=NAMES[owner],
                    authorUid=uid,
                    content=intro + "。含原文、解题步骤与易错提醒。",
                    images=[],
                    time=_today(),
                    views=86 - i * 8,
                    sold=0,
                    package=True,
                    hasPractice=True,
                    organized=True,
                    examples=True,
                    track="undergrad",
                )
            )
            db.setdefault("packages", {})[nid] = {"doc": d["id"], "v": 1}
        storage.write(c, db)
        c.execute("insert into imports values('demo-v051','{}')")
        return True


def load_personal_key():
    values = re.findall(
        r"sk-[a-zA-Z0-9_-]{20,}", (ROOT.parent / "API.txt").read_text("utf-8-sig")
    )
    if len(values) != 1:
        raise SystemExit("请在项目上级的 API.txt 中配置一条 DeepSeek Key。")
    os.environ["DEEPSEEK_KEY"] = values[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true")
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--showcase", action="store_true", help="独立的离线课堂实例")
    args = parser.parse_args()
    if args.showcase and args.ai:
        parser.error("课堂实例仅支持离线模式")
    port = 32789 if args.showcase else (32790 if args.ai else 32787)
    location = ROOT / "storage" / ("showcase-061" if args.showcase else "dev-meter")
    os.environ["LUX_ICP"] = ""
    os.environ.update(
        LUX_STORAGE_DIR=str(location),
        LUX_UPLOAD_DIR=str(location / "uploads"),
        LUX_HTTPS="0",
        LUX_REVIEW_AI="1" if args.ai else "0", LUX_REVIEW_IMAGES="1" if args.ai else "0",
        LUX_SESSION_COOKIE=f"lux_demo_{port}",
        DEEPSEEK_KEY="",
    )
    if args.ai:
        load_personal_key()
    from main import app, PreviewServer, uvicorn

    # Only this local classroom instance has these credentials.
    password_path = location / "classroom.txt"
    if not password_path.exists():
        with password_path.open("x", encoding="utf8") as f:
            f.write(secrets.token_hex(5))
    password = password_path.read_text("utf8").strip()
    if not 6 <= len(password) <= 32:
        raise SystemExit("演示口令文件无效。")
    seed(password)
    # This role exists in the isolated classroom process only, never in main.py.
    from backend import app as classroom, storage
    with storage.sql() as c:
        db=storage.read(c)
        if c.execute("select 1 from imports where digest='demo-v051'").fetchone():
            classroom.OWNER_UID=db['accounts'][classroom._acc_key(NAMES[2])]['uid']
    print('仅本机演示：星野同学可在「我的账户」查看审核记录。',flush=True)
    print(
        "演示昵称："
        + " / ".join(NAMES)
        + f"。本机演示口令见 storage/{location.name}/classroom.txt。",
        flush=True,
    )
    print(
        f"仅限本机演示 | http://127.0.0.1:{port}/ | "
        + ("DeepSeek 已加载，使用前需授权" if args.ai else "离线模式"),
        flush=True,
    )
    server = uvicorn.Server if args.no_open else PreviewServer
    server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False)).run()


if __name__ == "__main__":
    main()
