"""Locally authored application questions. Never remove random words from sources."""

from .clarity import python_question, is_change
import random
import re


def topic(text):
    for key, pattern in [
        (
            "corner",
            r"绝对值.{0,35}(导数|可导|折点|斜率|拆分)|左右导数|单侧导数|\|x\|.{0,20}导",
        ),
        ("continuity", r"可导.{0,12}连续|连续.{0,15}可导"),
        ("product", r"乘积法则|乘积.{0,8}导数|积的求导"),
        ("power", r"幂函数.{0,20}导|多项式求导|x\s*\^\s*[n2-9].{0,12}导数"),
        ("rate", r"导数定义|瞬时变化率|导数的定义|差商|导数.{0,8}切线"),
    ]:
        if re.search(pattern, text):
            return key


HINTS = {
    "rate": "先区分一个时刻和一段时间。把增量记作 h，写出 [f(a+h)−f(a)]/h，先约分，再看 h 趋近 0 时还剩什么。",
    "corner": "把绝对值在折点两侧分别去掉。左边的斜率和右边相同吗？函数值接得上，只能说明连续。",
    "continuity": "可导推出连续，而不是反过来。试着画出 y=|x|，观察原点是否只有一条切线。",
    "product": "先写出两项 u′v 和 uv′。求一个因子的导数时，另一个因子要保持原值。你漏掉了哪一项？",
    "power": "先把指数放到系数的位置，再把指数减一，最后代入横坐标。常数项不会影响斜率。",
}


def calculus(key, level, i):
    # Each case yields the task, exact target, derivation, distractor → misconception.
    a = 2 + i % 7
    b = 1 + (i // 7) % 4
    x = 1 + (i // 2) % 4
    if key == "rate":
        if level == 1:
            return (
                f"小车在 t 秒时的位移为 $s(t)={a}t^2+{b}$ 米。第 {x} 秒末的瞬时速度是多少 m/s？",
                2 * a * x,
                f"差商为 {a}(2×{x}+h)，令 h 趋近 0 得 2×{a}×{x}。",
                {
                    a * x: "这是从 0 到该时刻的平均速度。",
                    a * (2 * x + 1): "这是接下来一秒的平均速度。",
                    a: "二次项系数不等于导数。",
                },
            )
        if level == 2:
            return (
                f"曲线 $y={a}x^2+{b}$ 在 x={x} 处的切线与 y 轴交点的纵坐标是多少？",
                b - a * x * x,
                f"切线斜率为 {2 * a * x}，截距等于切点纵坐标 {a * x * x + b} 减去斜率乘 {x}。",
                {
                    2 * a * x: "这是斜率，不是截距。",
                    a * x * x + b: "这是切点纵坐标。",
                    b: "曲线与切线在 y 轴处不一定相交于同一点。",
                },
            )
        return (
            f"已知 f′({x})={a}，求 h→0 时 [f({x}+{b + 1}h)−f({x}−h)]/h 的极限。",
            a * (b + 2),
            f"加减 f({x}) 拆成两个差商，前段贡献 {b + 1}×{a}，后段贡献 {a}，相加。",
            {
                a: "两个增量都要换算。",
                a * (b + 1): "漏掉了左侧增量。",
                a * b: "左侧差商前还有一个负号。",
            },
        )
    if key == "power":
        n = 2 + i % 3
        c = 1 if level == 1 else a
        t = 0 if level == 1 else b
        base = c * n * x ** (n - 1)
        expr = f"{c if c > 1 else ''}x^{n}" + (f"+{t}x" if t else "")
        if level == 3:
            return (
                f"已知 $f(x)=m\\cdot x^{n}+{t}x$，曲线在 x={x} 处切线斜率为 {base + t}，求 m。",
                c,
                f"f′({x})={n * x ** (n - 1)}m+{t}，先减去 {t}，再除以 {n * x ** (n - 1)}。",
                {
                    base: "还需除以幂函数的导数。",
                    -c: "切线斜率为正，检查移项符号。",
                    c * n: "求导后还有指数乘在系数上。",
                },
            )
        return (
            f"设 $f(x)={expr}+{a + 1}$，求 $f'({x})$。",
            base + t,
            f"$f'(x)={c * n}x^{n - 1}"
            + (f"+{t}" if t else "")
            + f"$。常数项导数为 0，再代入 x={x}。",
            {
                base // n + t: "求导时漏乘原指数。",
                base * x + t: "指数需要减一再代入。",
                base + t + a + 1: "常数项的导数是零。",
            },
        )
    if key == "product":
        u, v, du, dv = a, x + b, b, 1 + (i * 3) % 7
        first, second = du * v, u * dv
        if level == 1:
            stem = (
                f"在 x={x} 处，u={u}，v={v}，u′={du}，v′={dv}。求乘积 uv 在该点的导数。"
            )
        elif level == 2:
            u = x * x + a
            du = 2 * x
            dv = 1
            first, second = du * v, u
            stem = f"设 $g(x)=(x^2+{a})(x+{b})$，求 $g'({x})$。"
        else:
            return (
                f"已知 g=uv，在 x={x} 处 g′={first + second}，u={u}，u′={du}，v={v}。求此处 v′。",
                dv,
                f"由 g′=u′v+uv′，得 v′=({first + second}−{first})/{u}。",
                {
                    second: "还需除以 u 的值。",
                    first: "这是 u′v。",
                    -dv: "检查移项方向。",
                },
            )
        return (
            stem,
            first + second,
            f"$(uv)'=u'v+uv'={du}\\times {v}+{u}\\times {dv}$。",
            {
                first: "只对第一个因子求了导。",
                second: "漏掉了第一项 u′v。",
                du * dv: "乘积的导数并非两个导数直接相乘。",
            },
        )
    if key == "corner":
        if level == 1:
            return (
                f"函数 f(x)={a}|x−{x}| 在 x={x} 处的左导数是多少？",
                -a,
                f"在左侧，|x−{x}|={x}−x，因此左导数是 −{a}；右导数为 {a}。",
                {
                    a: "这是右导数。",
                    0: "折点处函数值为零，不代表左导数为零。",
                    -1: "不要漏掉绝对值前的系数。",
                },
            )
        if level == 2:
            return (
                f"f(x)={a}|x−{x}|+{b}x。在 x={x} 处，右导数减左导数等于多少？",
                2 * a,
                f"两侧斜率分别为 {b}−{a} 和 {b}+{a}，线性项的贡献抵消。",
                {
                    -2 * a: "减法顺序颠倒了。",
                    a: "两边的斜率都发生变化。",
                    0: "连续不等于两侧斜率相同。",
                },
            )
        return (
            f"f(x)=m|x−{x}|+{a}|{x}−x|+{b}x 在 x={x} 处可导，求 m。",
            -a,
            f"两个绝对值相等，两侧斜率差为 2(m+{a})。令差为零。",
            {
                a: "绝对值内部换符号并不会改变绝对值。",
                0: "第二个绝对值也会形成折点。",
                b: "线性项不影响两侧斜率差。",
            },
        )
    if key == "continuity":
        val = a * x + b
        stem = f"当 x≠{x} 时 f(x)={a}x+{b}，当 x={x} 时 f(x)=m。"
        if level > 1:
            stem = f"当 x<{x} 时 f(x)={a}x+{b}，否则 f(x)={a}x+m。"
            if level == 3:
                stem = f"当 x<{x} 时 f(x)={a}x+{b}，否则 $f(x)=(x-{x})^2+{a}x+m$。"
            val = b
        return (
            stem + f"若 f 在 x={x} 处可导，求 m。",
            val,
            f"可导必连续。左极限为 {a * x + b}，令它等于该点函数值"
            + (f" {a * x}+m" if level > 1 else " m")
            + f"。代回后两侧斜率也都为 {a}。",
            {
                a: "斜率不一定等于 m。",
                -val: "连续要求相等而不是互为相反数。",
                0: "必须先让函数值与极限一致。",
            },
        )


def concept(key, i):
    """The first alternative is the only valid conclusion; shuffle before serving."""
    x = 1 + i % 7
    a = 2 + (i // 7) % 6
    if key == "continuity":
        return (
            f"只知道 f 在 x={x} 处可导。以下哪一项一定成立？",
            f"f 在 x={x} 处连续",
            {
                f"f′({x}) 必为正": "常数函数的导数为 0。",
                f"f 在 x={x} 处有极值": "直线 y=x 可导，但没有极值。",
                f"f({x})=0": "可导不限制函数值。",
            },
            "函数增量等于差商乘自变量增量。差商趋于有限值，增量趋于零，因此函数连续。",
        )
    if key == "corner":
        return (
            f"观察 f(x)={a}|x−{x}|。在 x={x} 处，哪种描述准确？",
            "连续但不可导",
            {
                "不连续": "左右函数值都趋于零。",
                "可导且导数为零": "有极小值不代表一定可导。",
                f"可导且导数为 {a}": "这只是右导数。",
            },
            f"两侧极限都等于函数值 0，但左右导数分别是 −{a} 和 {a}，所以不存在双侧导数。",
        )
    if key == "rate":
        return (
            f"水箱水量 V(t) 的单位是升，t 以分钟计。V′({x})=−{a} 表示什么？",
            f"第 {x} 分钟末，水量正以每分钟 {a} 升的速率减少",
            {
                f"第 {x} 分钟末剩下 {a} 升": "导数不是水量。",
                f"接下来一分钟恰好流出 {a} 升": "瞬时变化率不能保证未来一分钟恒定。",
                f"此时水量每分钟增加 {a} 升": "导数为负，变化方向相反。",
            },
            "导数的单位是升/分钟。负号表示减少，它只描述这个时刻的局部趋势。",
        )
    if key == "product":
        return (
            f"两可导函数满足 u({x})=0、v({x})={a}。已知 v′({x})，还需要哪个量才能确定 (uv)′({x})？",
            f"u′({x})",
            {
                f"u({x + 1})": "另一个点的函数值不能决定此处的导数。",
                f"v({x + 1})": "缺少的是 u 的局部变化率。",
                "无需其他信息，乘积导数为零": "函数值为零不代表导数为零。",
            },
            f"乘积法则中第二项 uv′ 为 0，第一项为 {a}u′({x})。",
        )
    return (
        f"将曲线 $y=x^{a}$ 整体向上平移 {x} 个单位。相同横坐标处的切线斜率怎样变化？",
        "不变",
        {
            f"增加 {x}": "增加的是纵坐标，不是斜率。",
            f"减少 {x}": "平移没有改变两点间的高度差。",
            "所有斜率都变成零": "常数项的导数为零，幂函数项仍保留。",
        },
        "平移只使函数多出常数项，求导时该项为零。",
    )


def local_question(k, kind, level, index, previous="", template=None):
    quote = k["quote"]
    key = topic(quote)
    if not key and (q:=python_question(k,kind,index,level,template)):
        if not is_change(previous,q['stem']):return
        if kind=='单选':random.shuffle(q['options'])
        return q
    category = f"{key}-{level}" if key else k["id"]
    opts = []
    feedback = {}
    if key and kind == "单选" and (level == 1 and index % 3 != 2) and not previous:
        category = key + "-concept"
        stem, ans, feedback, why = concept(key, index)
        opts = [ans, *feedback]
        random.shuffle(opts)
    elif key:
        stem, num, why, wrong = calculus(key, level, index)
        ans = str(num)
        feedback = {str(v): msg for v, msg in wrong.items() if v != num}
        if kind == "单选":
            for delta in (1, -1, 2, -2):
                if len(feedback) >= 3:
                    break
                feedback.setdefault(str(num + delta), "列式后再代入，检查运算顺序。")
            opts = [ans, *feedback]
            random.shuffle(opts)
        elif kind == "判断":
            truth = index % 2 == 0
            stem = f"{stem} 有同学给出的结果是 {ans if truth else next(iter(feedback))}。判断该结果是否正确。"
            opts = ["正确", "错误"]
            ans = opts[int(not truth)]
        elif kind == "简答":
            stem += " 写出推理步骤，说明使用的条件。"
        elif kind == "填空":
            stem += "（填一个数）"
        why += f" 所求值为 {num}。"
    else:
        # Only explicit, self-contained worked problems get an objective answer.
        m = re.fullmatch(
            r"(.{6,}?[？?。])\s*(?:解|答案)[：:]\s*([-+]?\d+(?:\.\d+)?)\s*[。]?", quote
        )
        if m and kind in ("计算", "填空"):
            stem, ans = m.groups()
            why = "对照原文例题，核对单位与代入值。"
        elif (
            kind == "简答"
            and len(quote) >= 10
            and "答案：" not in quote
            and len(k["name"]) < len(quote)
        ):
            stem = (
                f"围绕「{k['name']}」，解释核心结论，举一个实际例子并说明它的适用条件。"
            )
            ans = quote
            why = "自查：是否说明前提、结论和例子之间的对应关系？"
        else:
            return
    if re.sub(r"\s+", "", stem.split(" 有同学")[0]) == re.sub(
        r"\s+", "", previous.split(" 有同学")[0]
    ):
        return
    return dict(
        template=category,
        stem=stem,
        kind=kind,
        answer=ans,
        options=opts,
        kp=k["id"],
        source=k["source"],
        quote=quote,
        explanation=why,
        feedback=feedback,
    )
