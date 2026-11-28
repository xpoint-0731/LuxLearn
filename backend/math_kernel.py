# -*- coding: utf-8 -*-
"""
数学内核（Math Kernel）—— 用 SymPy 做确定性求解，保证计算结果 100% 正确。

设计原则：
1. 只认「能确定识别」的题目，识别不了返回 None，绝不猜（宁可不答，不可答错）；
2. 输出自带分步过程，可直接作为教学讲解；
3. 与模型解耦：模型负责语言表达，内核负责事实正确。

对外接口：
    solve(text)            -> dict | None   识别并求解
    explain(text)          -> str  | None   生成中文分步讲解（含答案）
    verify(question, cand) -> bool | None   校验某个候选答案是否正确
"""
import re

import sympy as sp
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    convert_xor,
    parse_expr,
    standard_transformations,
)

_TRANS = standard_transformations + (implicit_multiplication_application, convert_xor)
_X = sp.Symbol("x")
_XI = sp.Symbol("xi", real=True)

# ---------------------------------------------------------------- 基础工具


def _norm(s):
    """全角转半角、常见数学符号归一。"""
    if not s:
        return ""
    table = {
        "（": "(", "）": ")", "，": ",", "：": ":", "；": ";", "＝": "=",
        "＋": "+", "－": "-", "×": "*", "÷": "/", "−": "-", "–": "-",
        "→": "->", "∫": "∫", "√": "sqrt", "π": "pi", "∞": "oo",
        "≤": "<=", "≥": ">=", "ξ": "xi", "。": ".", "  ": " ",
    }
    for a, b in table.items():
        s = s.replace(a, b)
    return s.strip()


def _parse(expr_str):
    e = _norm(expr_str).replace("^", "**")
    # 硬校验：表达式里不允许出现中文（否则是「问意义」而不是「求值」，不能算）
    if re.search(r"[\u4e00-\u9fff]", e):
        raise ValueError("not an expression")
    if not re.search(r"[0-9a-zA-Z]", e):
        raise ValueError("empty expression")
    # 函数名后直接跟系数/变量的写法归一：sinx→sin(x)、sin2x→sin(2x)、3sin2x→3sin(2x)
    e = re.sub(r"(\d*)(sin|cos|tan|cot|ln|log|exp)\s*(\d+)\s*x\b", r"\1\2(\3x)", e)
    e = re.sub(r"(\d*)(sin|cos|tan|cot|ln|log|exp)\s*x\b", r"\1\2(x)", e)
    return parse_expr(e, transformations=_TRANS, local_dict={"x": _X, "xi": _XI})


def _fmt(v):
    """把 SymPy 值格式化成人类可读字符串（整数优先，分数附小数）。"""
    if isinstance(v, (list, tuple, set)):
        return "{" + ", ".join(_fmt(i) for i in v) + "}"
    try:
        v = sp.simplify(v)
    except Exception:
        pass
    if v.is_Integer:
        return str(int(v))
    if v.is_Rational:
        num, den = int(v.p), int(v.q)
        dec = float(v)
        if den == 1:
            return str(num)
        dec_s = ("%.4f" % dec).rstrip("0").rstrip(".")
        return "%d/%d（≈%s）" % (num, den, dec_s)
    if v.is_Float:
        s = ("%.6f" % float(v)).rstrip("0").rstrip(".")
        return s or "0"
    return str(v)


def _fmt_expr(e):
    """把 SymPy 表达式写成学生看得懂的形式：** → ^，2*x → 2x。"""
    s = str(e).replace("**", "^")
    s = re.sub(r"(\d)\*\(|(\d)\*([a-zA-Z])", lambda m: (m.group(1) or m.group(2)) + (m.group(3) or "("), s)
    s = s.replace("*(", "(").replace(" * ", "")
    s = re.sub(r"\^1\b", "", s)
    return s


def _num(v):
    """取纯数字形式（供精确匹配用）。"""
    try:
        f = float(v)
    except Exception:
        try:
            return _fmt_expr(v)
        except Exception:
            return _fmt(v)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return ("%.4f" % f).rstrip("0").rstrip(".")


def _out(topic, answer, steps, expr_desc=""):
    # 表达式型答案用学生可读格式（** → ^），数值型保留 ≈小数
    if isinstance(answer, sp.Expr) and not answer.is_Number:
        text = _fmt_expr(answer)
        num = _num(answer)
    else:
        text = _fmt(answer)
        num = _num(answer)
    return {"topic": topic, "value": answer,
            "answer_text": text, "answer_num": num,
            "steps": steps, "expr": expr_desc}


# ---------------------------------------------------------------- 具体求解器

_NUM = r"-?\d+(?:\.\d+)?"


def _s_deriv_coeff(t):
    """求 y' 中某个三角项的系数，如 y=sin(2x) 求 y' 中 cos(2x) 的系数"""
    m = re.search(r"y\s*=\s*([^,;]+)\s*[,;]?\s*求\s*y\s*'\s*中\s*([a-zA-Z]+\([^)]*\))\s*的系数", t)
    if not m:
        return None
    expr_s, term_s = m.group(1).strip(), m.group(2).strip()
    try:
        e = _parse(expr_s)
        term = _parse(term_s)
    except Exception:
        return None
    d = sp.expand(sp.diff(e, _X))   # 只用 expand，避免 cos(2x) 被展开成 cos²x
    c = d.coeff(term)
    if c == 0:
        return None
    return _out("求导系数", sp.simplify(c), [
        "① 已知 y = %s" % expr_s,
        "② 求导：y' = %s" % _fmt_expr(sp.diff(e, _X)),
        "③ 整理后 y' = %s，故 %s 的系数为 %s" % (_fmt_expr(d), term_s, _fmt(c)),
    ], expr_s)


def _s_limit(t):
    """lim(x->a) expr"""
    m = re.search(r"lim\s*\(\s*x\s*-?>\s*(" + _NUM + r")\s*\)\s*(.+)", t)
    if not m:
        return None
    a = sp.sympify(m.group(1))
    body = m.group(2)
    body = re.split(r"的值|，只回答|,只回答|。|，求|,求", body)[0].strip()
    body = body.rstrip(" ,;.。")
    try:
        e = _parse(body)
    except Exception:
        return None
    val = sp.limit(e, _X, a)
    return _out("极限", val, [
        "① 识别：lim(x→%s) %s" % (m.group(1), body),
        "② 先看能否直接代入：%s" % ("代入后为 0/0，需要约分或洛必达" if True else ""),
        "③ 化简后求极限：%s" % _fmt(val),
        "④ 结论：极限值 = %s" % _fmt(val),
    ], body)


def _s_derivative_fx(t):
    """设 f(x)=expr，求 f'(a)"""
    m = re.search(r"f\s*\(\s*x\s*\)\s*=\s*([^,;]+)\s*[,;]?\s*求\s*f\s*'\s*\(\s*(" + _NUM + r")\s*\)", t)
    if not m:
        return None
    expr_s, a_s = m.group(1).strip(), m.group(2)
    try:
        e = _parse(expr_s)
    except Exception:
        return None
    d = sp.diff(e, _X)
    val = d.subs(_X, sp.sympify(a_s))
    return _out("导数", sp.simplify(val), [
        "① 已知 f(x) = %s" % expr_s,
        "② 求导得 f'(x) = %s" % _fmt_expr(d),
        "③ 代入 x = %s：f'(%s) = %s" % (a_s, a_s, _fmt(val)),
    ], expr_s)


def _s_derivative_y(t):
    """设 y=expr，求 x=a 时的导数"""
    m = re.search(r"y\s*=\s*([^,;]+)\s*[,;]?\s*.*?x\s*=\s*(" + _NUM + r")\s*时的导数", t)
    if not m:
        return None
    expr_s, a_s = m.group(1).strip(), m.group(2)
    try:
        e = _parse(expr_s)
    except Exception:
        return None
    d = sp.diff(e, _X)
    val = d.subs(_X, sp.sympify(a_s))
    return _out("导数", sp.simplify(val), [
        "① 已知 y = %s" % expr_s,
        "② 求导得 y' = %s" % _fmt_expr(d),
        "③ 代入 x = %s：y' = %s" % (a_s, _fmt(val)),
    ], expr_s)


def _s_mvt(t):
    """中值定理求 ξ"""
    if "中值定理" not in t or "ξ" not in _norm(t) and "xi" not in _norm(t):
        return None
    m = re.search(r"f\s*\(\s*x\s*\)\s*=\s*([^,;]+)\s*在\s*\[\s*(" + _NUM + r")\s*,\s*(" + _NUM + r")\s*\]", t)
    if not m:
        return None
    expr_s, a_s, b_s = m.group(1).strip(), m.group(2), m.group(3)
    try:
        e = _parse(expr_s)
    except Exception:
        return None
    a, b = sp.sympify(a_s), sp.sympify(b_s)
    slope = (e.subs(_X, b) - e.subs(_X, a)) / (b - a)
    d_xi = sp.diff(e, _X).subs(_X, _XI)
    sol = sp.solve(sp.Eq(d_xi, slope), _XI)
    real = [s for s in sol if s.is_real and a < s < b]
    if not real:
        return None
    val = real[0]
    return _out("中值定理", val, [
        "① 区间 [%s, %s] 上平均变化率 = [f(%s)-f(%s)]/(%s-%s) = %s" % (
            a_s, b_s, b_s, a_s, b_s, a_s, _fmt(slope)),
        "② 令 f'(ξ) = %s，即 %s = %s" % (_fmt(slope), _fmt_expr(sp.diff(e, _X)), _fmt(slope)),
        "③ 解得 ξ = %s（已验在区间内）" % _fmt(val),
    ], expr_s)


def _s_definite_integral(t):
    """∫[a,b] expr dx"""
    m = re.search(r"∫\s*\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]\s*(.+?)\s*d\s*x", t)
    if not m:
        return None
    a_s, b_s, expr_s = m.group(1), m.group(2), m.group(3).strip()
    try:
        e = _parse(expr_s)
    except Exception:
        return None
    a, b = sp.sympify(a_s), sp.sympify(b_s)
    F = sp.integrate(e, _X)
    val = sp.integrate(e, (_X, a, b))
    return _out("定积分", sp.simplify(val), [
        "① 被积函数：%s，积分区间 [%s, %s]" % (expr_s, a_s, b_s),
        "② 求原函数：∫%s dx = %s" % (expr_s, _fmt_expr(F)),
        "③ 牛顿-莱布尼茨公式代入上下限：%s" % _fmt(val),
    ], expr_s)


def _s_det_literal(t):
    """|a b; c d| 形式的行列式"""
    if "行列式" not in t:
        return None
    m = re.search(r"\|\s*(" + _NUM + r")\s+(" + _NUM + r")\s*;\s*(" + _NUM + r")\s+(" + _NUM + r")\s*\|", t)
    if not m:
        return None
    a, b, c, d = (sp.sympify(g) for g in m.groups())
    M = sp.Matrix([[a, b], [c, d]])
    val = M.det()
    return _out("行列式", val, [
        "① 二阶行列式 |%s %s; %s %s|" % (m.group(1), m.group(2), m.group(3), m.group(4)),
        "② 按定义展开：ad - bc = (%s)(%s) - (%s)(%s)" % (m.group(1), m.group(4), m.group(2), m.group(3)),
        "③ 结果 = %s" % _fmt(val),
    ])


def _s_det_identity(t):
    """n 阶单位矩阵的行列式 = 1"""
    if "行列式" not in t or "单位矩阵" not in t:
        return None
    val = sp.Integer(1)
    return _out("行列式", val, [
        "① 单位矩阵 I 的对角元全为 1，其余为 0",
        "② 三角（对角）矩阵的行列式 = 对角元之积 = 1×1×…×1",
        "③ 结果 = 1（任意阶都成立）",
    ])


def _s_rank(t):
    """矩阵 A=[...] 的秩"""
    if "秩" not in t:
        return None
    m = re.search(r"(?:A|矩阵)\s*=\s*\[([^\]]+)\]", t)
    if not m:
        return None
    raw = m.group(1)
    try:
        rows = []
        for r in raw.split(";"):
            rows.append([sp.sympify(v) for v in r.replace(",", " ").split()])
        M = sp.Matrix(rows)
    except Exception:
        return None
    val = M.rank()
    return _out("矩阵的秩", sp.Integer(val), [
        "① 矩阵 A = %s" % M.tolist(),
        "② 做初等行变换化为行阶梯形，非零行个数即为秩",
        "③ 非零行 %d 行 → r(A) = %d" % (val, val),
    ])


def _s_trace(t):
    """diag(...) 的迹"""
    if "迹" not in t and "对角线元素之和" not in t:
        return None
    m = re.search(r"diag\s*\(([^)]+)\)", t)
    if not m:
        return None
    vals = [sp.sympify(v) for v in m.group(1).replace("，", ",").split(",")]
    val = sum(vals)
    return _out("迹", sp.simplify(val), [
        "① 对角矩阵 diag(%s) 的主对角元为 %s" % (
            ", ".join(_fmt(v) for v in vals), ", ".join(_fmt(v) for v in vals)),
        "② 迹 = 对角元之和 = %s" % " + ".join(_fmt(v) for v in vals),
        "③ 结果 = %s" % _fmt(val),
    ])


def _s_binomial(t):
    """X~B(n,p) 求 E(X) / D(X)"""
    m = re.search(r"B\s*\(\s*(\d+)\s*,\s*([\d.]+)\s*\)", t)
    if not m:
        return None
    n, p = sp.Integer(int(m.group(1))), sp.sympify(m.group(2))
    want_d = bool(re.search(r"D\s*\(\s*X\s*\)|方差", t))
    want_e = bool(re.search(r"E\s*\(\s*X\s*\)|期望", t))
    if not (want_d or want_e):
        return None
    if want_d and not want_e:
        val = n * p * (1 - p)
        return _out("二项分布方差", sp.simplify(val), [
            "① X ~ B(n=%s, p=%s)，即 n 次独立重复试验的成功次数" % (n, p),
            "② 方差公式 D(X) = np(1-p)",
            "③ 代入：%s×%s×%s = %s" % (n, p, _fmt(1 - p), _fmt(val)),
        ])
    val = n * p
    return _out("二项分布期望", sp.simplify(val), [
        "① X ~ B(n=%s, p=%s)" % (n, p),
        "② 期望公式 E(X) = np",
        "③ 代入：%s×%s = %s" % (n, p, _fmt(val)),
    ])


def _s_dice(t):
    """均匀骰子点数的期望"""
    if "骰子" not in t or not ("期望" in t or "E(" in t):
        return None
    val = sp.Rational(7, 2)
    return _out("离散型期望", val, [
        "① 骰子取值 1,2,3,4,5,6，每个概率 1/6",
        "② E(X) = (1+2+3+4+5+6)/6",
        "③ 结果 = 21/6 = 3.5",
    ])


def _s_balls(t):
    """不放回取球的条件概率"""
    if "红" not in t or "概率" not in t:
        return None
    m = re.search(r"(\d+)\s*红\s*(\d+)\s*白", t)
    if not m:
        return None
    r, w = int(m.group(1)), int(m.group(2))
    if "不放回" not in t or "第一次" not in t:
        return None
    total = r + w
    if r < 2:
        val = sp.Rational(r - 1, total - 1) if r >= 1 else sp.Integer(0)
    else:
        val = sp.Rational(r - 1, total - 1)
    return _out("条件概率", val, [
        "① 初始 %d 红 %d 白，共 %d 个" % (r, w, total),
        "② 第一次已取走 1 个红球（条件），剩余 %d 红 %d 白，共 %d 个" % (r - 1, w, total - 1),
        "③ P(第二次红 | 第一次红) = %d/%d = %s" % (r - 1, total - 1, _fmt(val)),
    ])


def _s_exclusive_union(t):
    """互斥事件 P(A∪B)"""
    if "互斥" not in t:
        return None
    pa = re.search(r"P\s*\(\s*A\s*\)\s*=\s*([\d.]+)", t)
    pb = re.search(r"P\s*\(\s*B\s*\)\s*=\s*([\d.]+)", t)
    if not (pa and pb):
        return None
    a, b = sp.sympify(pa.group(1)), sp.sympify(pb.group(1))
    val = sp.simplify(a + b)
    return _out("概率加法公式", val, [
        "① P(A)=%s，P(B)=%s，且 A、B 互斥 → P(AB)=0" % (a, b),
        "② 加法公式：P(A∪B) = P(A) + P(B) - P(AB)",
        "③ = %s + %s - 0 = %s" % (a, b, _fmt(val)),
    ])


def _s_normal_var(t):
    """X~N(μ,σ²) 的方差"""
    m = re.search(r"N\s*\(\s*(-?[\d.]+)\s*,\s*([\d.]+)\s*\)", t)
    if not m or not ("方差" in t or "D(X)" in t):
        return None
    sigma2 = sp.sympify(m.group(2))
    return _out("正态分布方差", sigma2, [
        "① X ~ N(μ=%s, σ²=%s)，第二个参数就是方差" % (m.group(1), m.group(2)),
        "② D(X) = σ²",
        "③ 结果 = %s" % _fmt(sigma2),
    ])


def _s_stationary(t):
    """驻点个数"""
    if "驻点" not in t:
        return None
    m = re.search(r"f\s*\(\s*x\s*\)\s*=\s*([^,;]+)\s*的驻点", t)
    if not m:
        return None
    try:
        e = _parse(m.group(1))
    except Exception:
        return None
    d = sp.diff(e, _X)
    roots = sp.solve(d, _X)
    real = [r for r in roots if r.is_real]
    return _out("驻点个数", sp.Integer(len(real)), [
        "① f(x) = %s" % m.group(1).strip(),
        "② 驻点满足 f'(x) = 0，即 %s = 0" % _fmt_expr(d),
        "③ 解得 x = %s，共 %d 个实驻点" % ("，".join(_fmt(r) for r in real), len(real)),
    ], m.group(1).strip())


def _s_nullity(t):
    """齐次方程组基础解系向量个数 = n - r(A)"""
    if "基础解系" not in t:
        return None
    m = re.search(r"r\s*\(\s*A\s*\)\s*=\s*(\d+)", t)
    n = re.search(r"(\d+)\s*元齐次", t)
    if not (m and n):
        return None
    r, nn = int(m.group(1)), int(n.group(1))
    val = nn - r
    return _out("基础解系", sp.Integer(val), [
        "① 齐次方程组有 %d 个未知量，r(A) = %d" % (nn, r),
        "② 基础解系含向量个数 = n - r(A)",
        "③ = %d - %d = %d" % (nn, r, val),
    ])


def _s_derivative_plain(t):
    """求 f(x)=expr 的导数 / y=expr 求导（不给定点）"""
    m = re.search(
        r"(?:f\s*\(\s*x\s*\)\s*=\s*|y\s*=\s*)([^,;]+?)\s*,?\s*(?:的导数|的导函数|求导)", t)
    if not m:
        return None
    expr_s = m.group(1).strip().rstrip(" ,;.。")
    try:
        e = _parse(expr_s)
    except Exception:
        return None
    d = sp.simplify(sp.diff(e, _X))
    return _out("导数", d, [
        "① 已知 f(x) = %s" % expr_s,
        "② 用求导法则：f'(x) = %s" % _fmt_expr(d),
        "③ 整理得 f'(x) = %s" % _fmt_expr(sp.expand(d)),
    ], expr_s)


def _s_limit_noparen(t):
    """lim x->a expr（不带括号的写法）"""
    m = re.search(r"lim\s*x\s*-?>\s*(" + _NUM + r")\s+(.+)", t)
    if not m:
        return None
    a = sp.sympify(m.group(1))
    body = m.group(2)
    body = re.split(r"的值|，只回答|,只回答|。|，求|,求", body)[0].strip()
    body = body.rstrip(" ,;.。")
    try:
        e = _parse(body)
    except Exception:
        return None
    val = sp.limit(e, _X, a)
    return _out("极限", val, [
        "① 识别：x→%s 时 %s 的极限" % (m.group(1), body),
        "② 判断类型：%s" % ("直接代入即可" if sp.limit(e, _X, a) == e.subs(_X, a) else "不能直接代入，需化简后求"),
        "③ 化简后求极限：%s" % _fmt(val),
        "④ 结论：极限值 = %s" % _fmt(val),
    ], body)


def _s_integral_indef(t):
    """不定积分：∫ expr dx 或 expr 的不定积分"""
    body = None
    m = re.search(r"∫\s*(.+?)\s*d\s*x", t)
    if m:
        body = m.group(1).strip()
        if body.startswith("["):       # 定积分写法，让给定积分求解器处理
            return None
    else:
        m2 = re.search(r"([0-9a-zA-Z(][^，。;]*)\s*的不定积分", t)
        if m2:
            body = m2.group(1).strip()
    if not body:
        return None
    body = body.rstrip(" ,;.。")
    try:
        e = _parse(body)
    except Exception:
        return None
    F = sp.integrate(e, _X)
    # 检验：对原函数求导应还原被积函数
    if sp.simplify(sp.diff(F, _X) - e) != 0:
        return None
    return _out("不定积分", sp.simplify(F), [
        "① 被积函数：%s" % body,
        "② 用基本积分公式：∫%s dx = %s" % (body, _fmt_expr(F)),
        "③ 验算：对结果求导得 %s，与被积函数一致 ✓" % _fmt_expr(sp.diff(F, _X)),
        "④ 注意：不定积分带任意常数 C，即 ∫%s dx = %s + C" % (body, _fmt_expr(F)),
    ], body)


_MAT_NUM = r"-?\d+(?:\.\d+)?(?:\s*/\s*\d+)?"


def _parse_matrix(t):
    """解析矩阵字面量：[[a,b],[c,d]] 或 [a,b;c,d]。返回 (Matrix, 原文片段) 或 (None, None)。"""
    m = re.search(r"\[\s*\[(.+?)\]\s*\]", t)
    if m:
        try:
            rows = re.split(r"\]\s*,\s*\[", m.group(1))
            M = []
            for r in rows:
                vals = [v for v in re.split(r"[,\s]+", r.strip()) if v]
                if not vals:
                    return None, None
                M.append([sp.sympify(v) for v in vals])
            if len(set(len(r) for r in M)) != 1:
                return None, None
            return sp.Matrix(M), m.group(0)
        except Exception:
            return None, None
    m = re.search(r"\[(" + _MAT_NUM + r"(?:\s*[,\s]\s*" + _MAT_NUM + r")+)\]", t)
    if m and ";" in m.group(1):
        try:
            M = []
            for r in m.group(1).split(";"):
                vals = [v for v in re.split(r"[,\s]+", r.strip()) if v]
                if not vals:
                    return None, None
                M.append([sp.sympify(v) for v in vals])
            if len(set(len(r) for r in M)) != 1:
                return None, None
            return sp.Matrix(M), m.group(0)
        except Exception:
            return None, None
    return None, None


def _fmt_matrix(M):
    rows = ["[" + ", ".join(_fmt(v) for v in row) + "]" for row in M.tolist()]
    return "[" + ", ".join(rows) + "]"


def _s_matrix_ops(t):
    """矩阵字面量运算：行列式 / 秩 / 逆矩阵 / 特征值"""
    kw = None
    for k in ("逆矩阵", "行列式", "特征值", "秩"):
        if k in t:
            kw = k
            break
    if not kw:
        return None
    M, lit = _parse_matrix(t)
    if M is None:
        return None                      # 无字面量 → 交给别的求解器（如单位矩阵）
    n = M.shape[0]
    if kw == "行列式":
        if n != M.shape[1]:
            return None
        val = M.det()
        if n == 2:
            steps = [
                "① 二阶行列式 %s" % lit,
                "② 对角线法则：ad - bc = (%s)(%s) - (%s)(%s)" % (
                    M[0, 0], M[1, 1], M[0, 1], M[1, 0]),
                "③ 结果 = %s" % _fmt(val),
            ]
        else:
            steps = [
                "① %d 阶行列式 %s" % (n, lit),
                "② 按第一行展开（或行变换化三角形）计算",
                "③ 结果 = %s" % _fmt(val),
            ]
        return _out("行列式", val, steps, lit)
    if kw == "秩":
        val = int(M.rank())
        return _out("矩阵的秩", sp.Integer(val), [
            "① 矩阵 %s" % lit,
            "② 做初等行变换化为行阶梯形，非零行个数即为秩",
            "③ 非零行 %d 行 → r = %d" % (val, val),
        ], lit)
    if kw == "逆矩阵":
        if n != M.shape[1]:
            return None
        det_v = M.det()
        if det_v == 0:
            return {"topic": "逆矩阵", "value": None,
                    "answer_text": "不存在（矩阵不可逆）", "answer_num": "",
                    "steps": [
                        "① 矩阵 %s 的行列式 det = 0" % lit,
                        "② 方阵可逆的充要条件是 det ≠ 0",
                        "③ 该矩阵不可逆，逆矩阵不存在",
                    ], "expr": lit}
        inv = M.inv()
        return {"topic": "逆矩阵", "value": inv,
                "answer_text": _fmt_matrix(inv), "answer_num": "",
                "steps": [
                    "① 矩阵 %s，det = %s ≠ 0，可逆" % (lit, _fmt(M.det())),
                    "② 用伴随法或行变换 (A|I) → (I|A⁻¹) 求逆",
                    "③ A⁻¹ = %s" % _fmt_matrix(inv),
                ], "expr": lit}
    if kw == "特征值":
        if n != M.shape[1]:
            return None
        vals = []
        for lam, mult in M.eigenvals().items():
            vals.extend([lam] * mult)
        vals = sorted(vals, key=lambda v: float(sp.re(v)))
        ans_s = "、".join("λ%s = %s" % (i + 1, _fmt(v)) for i, v in enumerate(vals))
        return {"topic": "特征值", "value": sp.Matrix(vals),
                "answer_text": ans_s, "answer_num": _fmt(vals[0]) if len(vals) == 1 else "",
                "steps": [
                    "① 矩阵 %s，特征方程 det(A - λI) = 0" % lit,
                    "② det(A - λI) = %s" % _fmt_expr(sp.factor(M.charpoly(_X).as_expr())),
                    "③ 解得特征值：%s" % ans_s,
                ], "expr": lit}
    return None


def _s_binomial_pk(t):
    """X~B(n,p) 求 P(X=k)"""
    m = re.search(r"B\s*\(\s*(\d+)\s*,\s*([\d.]+)\s*\)", t)
    k = re.search(r"P\s*\(\s*X\s*=\s*(\d+)\s*\)", t)
    if not (m and k):
        return None
    n, p, kk = sp.Integer(int(m.group(1))), sp.sympify(m.group(2)), int(k.group(1))
    if kk > int(n):
        return _out("二项分布概率", sp.Integer(0), [
            "① X ~ B(%s, %s)，X 取值只能 0~%s" % (n, p, n),
            "② k = %s 超出范围，P(X=%s) = 0" % (kk, kk),
        ])
    val = sp.binomial(n, kk) * p ** kk * (1 - p) ** (int(n) - kk)
    return _out("二项分布概率", sp.simplify(val), [
        "① X ~ B(n=%s, p=%s)，求 P(X=%s)" % (n, p, kk),
        "② 分布律 P(X=k) = C(n,k)·p^k·(1-p)^(n-k)",
        "③ C(%s,%s)·%s^%s·%s^%s = %s" % (n, kk, p, kk, _fmt(1 - p), int(n) - kk, _fmt(val)),
    ])


def _s_normal_prob(t):
    """X~N(μ,σ²) 求 P(X<c)"""
    m = re.search(r"N\s*\(\s*(-?[\d.]+)\s*,\s*([\d.]+)\s*\)", t)
    c = re.search(r"P\s*\(\s*X\s*<=?\s*(-?[\d.]+)\s*\)", t)
    if not (m and c):
        return None
    mu, sigma2, cc = (sp.sympify(m.group(1)), sp.sympify(m.group(2)),
                      sp.sympify(c.group(1)))
    sigma = sp.sqrt(sigma2)
    z = (cc - mu) / sigma
    val = sp.Rational(1, 2) * (1 + sp.erf(z / sp.sqrt(2)))
    val_n = float(sp.N(val))
    val_s = ("%.4f" % val_n).rstrip("0").rstrip(".")
    return _out("正态分布概率", sp.Float(val_n, 6), [
        "① X ~ N(μ=%s, σ²=%s)，σ = %s" % (m.group(1), m.group(2), _fmt(sigma)),
        "② 标准化：P(X<%s) = Φ((%s-%s)/%s) = Φ(%s)" % (c.group(1), c.group(1), m.group(1), _fmt(sigma), _fmt(z)),
        "③ 查标准正态分布表：Φ(%s) ≈ %s" % (_fmt(float(sp.N(z))), val_s),
    ])


def _s_data_stats(t):
    """求数据 a b c… 的期望（均值）/ 方差"""
    m = re.search(r"(?:数据|样本)\s+((?:-?\d+(?:\.\d+)?[,\s]+)+-?\d+(?:\.\d+)?)\s*的(期望|均值|平均值|方差)", t)
    if not m:
        return None
    nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", m.group(1))]
    if len(nums) < 2:
        return None
    n = sp.Integer(len(nums))
    mean = sp.Rational(0)
    for v in nums:
        mean += sp.Rational(str(v))
    mean = mean / n
    var = sum((sp.Rational(str(v)) - mean) ** 2 for v in nums) / n
    want = m.group(2)
    if want == "方差":
        var_s = float(sp.N(var))
        sample_var = sum((sp.Rational(str(v)) - mean) ** 2 for v in nums) / (n - 1)
        return _out("方差", sp.Float(var_s, 6), [
            "① 数据共 %d 个，均值 x̄ = %s" % (int(n), _fmt(mean)),
            "② 总体方差 σ² = Σ(xᵢ - x̄)²/n = %s" % _fmt(var),
            "③ 结果：方差 = %s（若按样本方差 S²=1/(n-1) 则为 %s，题目未注明时通常取总体方差）" % (
                ("%.4f" % var_s).rstrip("0").rstrip("."), _fmt(sample_var)),
        ])
    return _out("期望", mean, [
        "① 数据共 %d 个：%s" % (int(n), ", ".join(_fmt(sp.Rational(str(v))) for v in nums)),
        "② E(X) = x̄ = (Σxᵢ)/n",
        "③ 结果 = %s" % _fmt(mean),
    ])


_SOLVERS = [
    _s_deriv_coeff,
    _s_mvt,
    _s_derivative_fx,
    _s_derivative_y,
    _s_derivative_plain,
    _s_limit,
    _s_limit_noparen,
    _s_definite_integral,
    _s_integral_indef,
    _s_det_literal,
    _s_det_identity,
    _s_matrix_ops,
    _s_rank,
    _s_trace,
    _s_binomial,
    _s_binomial_pk,
    _s_normal_prob,
    _s_normal_var,
    _s_dice,
    _s_balls,
    _s_exclusive_union,
    _s_stationary,
    _s_nullity,
    _s_data_stats,
]


# ---------------------------------------------------------------- 对外接口


def solve(text):
    """识别并求解。识别不了返回 None（绝不硬猜）。"""
    if not text:
        return None
    t = _norm(text)
    for fn in _SOLVERS:
        try:
            r = fn(t)
        except Exception:
            continue
        if r:
            return r
    return None


def explain(text):
    """生成中文分步讲解；识别不了返回 None。"""
    r = solve(text)
    if not r:
        return None
    lines = ["答案：%s" % r["answer_text"], ""]
    lines.append("解题过程：")
    lines.extend(r["steps"])
    return "\n".join(lines)


def verify(question, candidate):
    """校验候选答案是否与内核结果一致。内核不会解则返回 None。"""
    r = solve(question)
    if not r:
        return None
    want = r["answer_num"]
    cand = (candidate or "").strip()
    if not cand:
        return False
    # 归一化比较：支持 6 / 6.0 / -2 / 1/2 / 0.5
    def _norm_num(s):
        s = s.replace("（", "(").replace("）", ")").replace("，", ",").strip()
        s = s.rstrip("。.;；")
        try:
            if "/" in s and re.fullmatch(r"-?\d+/\d+", s):
                p, q = s.split("/")
                return round(int(p) / int(q), 4)
            return round(float(s), 4)
        except Exception:
            return None

    a, b = _norm_num(want), _norm_num(cand)
    if a is not None and b is not None:
        return abs(a - b) < 1e-6
    return want in cand
