"""Local reading labels and conservative practice quality gates. No code execution."""

import ast
import re
from decimal import Decimal

GENERIC = re.compile(
    r"(?:知识点|概念|定义|性质|公式|考点|特点|重点|例题|例子|例|结论|说明|用法|注意事项?|易错点|考法|反例|示例|核心概念|定理)\s*\d*$"
)
TOPICS = [
    ("循环控制 · break 与 continue", r"(?i)\bbreak\b|\bcontinue\b"),
    ("布尔运算 · 短路求值", r"短路|逻辑与|逻辑或"),
    ("字符串 · 重复与拼接", r"字符串.{0,30}(?:重复|拼接|乘法|\*)"),
    ("range 的取值范围", r"\brange\s*\("),
    ("变量与动态类型", r"动态类型|变量.{0,15}赋值"),
    ("函数与返回值", r"\breturn\b|函数返回值"),
    ("列表切片", r"列表.{0,12}切片"),
]


def label(text):
    text = re.sub(r"^[\s#*•·\-【\[]+|[】\]](?=[:：])", "", text.strip())
    body = text
    while True:
        first, sep, rest = (
            re.split(r"([：:。])", body, maxsplit=1)
            if re.search("[：:。]", body)
            else (body, "", "")
        )
        if not sep or not GENERIC.fullmatch(first.strip()) or not rest.strip():
            break
        body = rest.strip()
    if (
        body == text
        and sep
        and 0 < len(first.strip()) <= 20
        and not GENERIC.fullmatch(first.strip())
    ):
        return first.strip()
    for name, pattern in TOPICS:
        if re.search(pattern, body):
            return name
    noun = re.split(
        r"是指|指的是|是一|用于|可以|[：:。，,；;]|(?<=\w)是", body, maxsplit=1
    )[0].strip()
    return (noun if 2 <= len(noun) <= 20 else body[:20]) or "未命名段落"


def relabel(doc):
    # Works on the response copy only. Never renumber links, rewrite stored versions or merge unrelated attempts.
    seen = set()
    for k in doc["points"]:
        name = k["name"].strip()
        if not name or GENERIC.fullmatch(name):
            name = label(k["quote"])
        if GENERIC.fullmatch(name) or name in seen:
            name = f"{name} · {k['source']}"
        k["name"] = name
        seen.add(name)
    return doc


def option_key(value):
    value = value.strip().translate(str.maketrans("“”‘’", "\"\"''"))
    value = re.sub(r"^[A-D][.、．)）]\s*", "", value)
    if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value):
        return ("number", Decimal(value))
    if re.fullmatch(r"""(["']).*\1""", value) and value.count(value[0]) == 2:
        return ("string", value[1:-1])
    return ("text", re.sub(r"\s+", "", value).rstrip("。"))


def distinct_options(options):
    if any(
        len(s) > 300
        or re.search(
            r"即\s*\w*\s*=|因为|所以|得到字符串|重复.{0,4}次后|故选|^答案[:：]", s
        )
        for s in options
    ):
        return False
    keys = [option_key(s) for s in options]
    return len(set(keys)) == len(keys)


FENCE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)\n```", re.DOTALL | re.IGNORECASE)


def valid_code(stem):
    if len(stem) > 4000:
        return False
    blocks = FENCE.findall(stem)
    if not blocks:
        return not re.search(
            r"\bdef\s+\w+\s*\(|\bfor\s+\w+\s+in\s+range|(?:执行|阅读|运行).{0,10}(?:代码|程序).{0,70}\b\w+\s*=(?!=)",
            stem,
            re.DOTALL,
        )
    if len(blocks) != 1 or stem.count("```") != 2:
        return False
    try:
        tree = ast.parse(blocks[0])
    except (SyntaxError, ValueError, RecursionError):
        return False
    if not tree.body:
        return False
    if re.search("打印|输出", FENCE.sub("", stem)) and not any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "print"
        for n in ast.walk(tree)
    ):
        return False
    return True


def coherent_exercise(reply):
    """Check complete Python exercises only. Never execute model output."""
    if not re.search(r"```(?:python|py)\s", reply, re.I):
        return True
    blocks = FENCE.findall(reply)
    if not blocks or len(reply) > 8000 or reply.count("```") % 2:
        return False
    try:
        trees = [ast.parse(block) for block in blocks]
    except (SyntaxError, ValueError, RecursionError):
        return False
    prose = FENCE.sub("", reply).replace("`", "")
    if len(trees) == 1 and not re.search(r"(?:如果|假设|若|添加|加上|没有).{0,12}外层", prose):
        loops = [n for n in ast.walk(trees[0]) if isinstance(n, (ast.For, ast.While))]
        if re.search(r"(?:内外层|外层).{0,12}else", prose, re.I) and len(loops) == 2:
            if loops[1] in ast.walk(loops[0]) and not loops[0].orelse:
                return False
    return all(tree.body for tree in trees)


def fingerprint(stem):
    code = FENCE.findall(stem)
    return re.sub(
        r"[\s，。？?!：:、；;]+", "", code[0] if code else stem.split(" 有同学")[0]
    ).removesuffix("（填一个数）")


def is_change(before, after):
    if not before:
        return True
    a, b = map(fingerprint, (before, after))
    if a == b:
        return False
    # Renaming a variable or rephrasing the question is not a new numeric exercise.
    tokens = r"[-+]?\d+(?:\.\d+)?|[÷×*/%><≤≥≠]"
    numbers = re.findall(tokens, a)
    if numbers and numbers == re.findall(tokens, b):
        return False
    if not numbers and (a in b or b in a):
        return False
    return True


def python_question(k, kind, index, level, template=None):
    """Hand-authored templates; never run programs supplied by a user or model."""
    text = k["quote"]
    a = index % 7 + 2
    stop = 5 + index % 6
    if re.search(r"短路|逻辑与|布尔.{0,10}\band\b", text):
        template = "short-circuit"
        n = a * (level + 1) + index % 2
        code = f"def check(x):\n    return x > 0 and {n} % x == 0\n\nprint(check(0), check({a}))"
        answer = "False " + str(n % a == 0)
        choices = ["False False", "False True", "True True", "抛出 ZeroDivisionError"]
        why = f"0 > 0 为假，and 短路，不会对 0 取余。第二次调用中 {n} % {a} = {n % a}。"
        if kind in ("计算", "填空"):
            return
    elif re.search(
        r"循环语句|循环控制|循环.{0,15}跳过|\brange\b|\bcontinue\b|\bbreak\b", text
    ):
        template = "loop-skip"
        skip = level + 1
        code = f"s = 0\nfor i in range(1, {stop + 3}):\n    if i % {skip} == 0:\n        continue\n    if i > {stop}:\n        break\n    s += i\nprint(s)"
        terms = [i for i in range(1, stop + 1) if i % skip]
        total = sum(terms)
        answer = str(total)
        choices = [str(total + d) for d in (0, 1, -1, skip)]
        why = (
            f"跳过 {skip} 的倍数，超过 {stop} 后不再累加。实际累加的是 "
            + " + ".join(map(str, terms))
            + f" = {total}。"
        )
    elif re.search(r"字符串|动态类型|变量.{0,10}赋值", text):
        times = level + 1
        families = []
        if re.search(r"重复|乘法|相乘|\*", text):
            families.append("repeat")
        if re.search(r"拼接|连接|相加", text):
            families.append("join")
        if re.search(r"赋值|动态类型|绑定", text):
            families.append("rebind")
        if not families:
            return
        template = template if template in families else families[index % len(families)]
        if template == "join":
            code = f'x = "{a}"\ny = x + str({times} + 1)'
            value = f"{a}{times + 1}"
            trap = a + times + 1
            why = f"先做整数加法得到 {times + 1}，再转成字符串。两个字符串之间的 + 表示拼接。"
        elif template == "rebind":
            code = f'x = "{a}"\ny = x\nx = int(x) + {times}'
            value, trap = str(a), a + times
            why = f"y 保存的是原来的字符串。x 重新绑定到整数 {trap}，不改变 y 的类型和值。"
        else:
            template = "repeat"
            code = f'x = {a}\nx = "{a}"\ny = x * {times}'
            value, trap = str(a) * times, a * times
            why = f"第二次赋值后 x 是字符串，乘以整数 {times} 会重复 {times} 次，并不是数值乘法。"
        answer = f'str: "{value}"'
        choices = [answer, f"int: {value}", f'str: "{trap}"', f"int: {trap}"]
        if kind in ("计算", "填空"):
            return
    else:
        return
    question = (
        "执行后，y 的类型和值是什么？" if "y = x" in code else "这段程序会输出什么？"
    )
    if kind == "判断":
        correct = index % 2 == 0
        candidate = answer if correct else next(v for v in choices if v != answer)
        question = f"判断：{('y 的类型和值' if 'y = x' in code else '程序输出')}为 {candidate}。"
        why += f" 正确结果为 {answer}。"
        choices = ["正确", "错误"]
        answer = choices[int(not correct)]
    elif kind == "简答":
        question += " 请解释执行顺序。"
    stem = f"{question}\n```python\n{code}\n```"
    return dict(
        template=template,
        stem=stem,
        kind=kind,
        answer=answer,
        options=choices if kind in ("判断", "单选") else [],
        kp=k["id"],
        source=k["source"],
        quote=text,
        explanation=why,
        feedback={},
    )
