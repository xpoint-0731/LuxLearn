"""笔记练习的文本筛选、模型依据核对和单值判分。只处理文本，不执行表达式。"""
import re
from fractions import Fraction


# 旧版没有独立的素材字段；只提取有教学内容的行，不能把整段商品文案交给模型。
_EXAMPLE = re.compile(r"^例(?:题)?\s*\d*\s*[.、:：]?\s*(.{4,}?)\s*(?:解答|解|答案|答)[:：]\s*(.+)$")
_POINT = re.compile(r"^.{0,20}?(?:定义|公式|定理|性质|法则|原理|结论|引理|推论|典型题型|离散型|连续型)\s*[:：]\s*\S.{3,}$")
_PROMO = re.compile(r"期末冲刺|适合考前|考前必备|重点清晰|购买|互换|扫码|包过|附赠|欢迎咨询|售价[:：]")


def study_lines(text, concepts):
    points, examples = [], []
    for line in text.splitlines():
        line = re.sub(r"^(?:\d+[.、)]|[·•*-])\s*", "", line.strip())
        if not line or len(line) > 500 or _PROMO.search(line):
            continue
        example = _EXAMPLE.fullmatch(line)
        if example:
            examples.append(example.groups())
        elif len(line) <= 160 and (_POINT.fullmatch(line) or (
            line.startswith(concepts) and re.search(r"(?:是指|是|等于|表示|称为|定义为|当且仅当|[:：=]).{4,}", line)
        )):
            points.append(line)
    return list(dict.fromkeys(points)), list(dict.fromkeys(examples))


def has_evidence(question, text):
    """依据必须是实际输入中的摘录，且知识点要同时出现在题干和摘录中。"""
    kp = question.get("kp", "").strip()
    quote = question.get("evidence", "").strip()
    return (len(kp) >= 2 and kp not in {"综合", "定义", "公式", "定理", "例题", "性质"}
            and len(quote) >= 8 and any(quote in line for line in text.splitlines())
            and kp in quote and kp in question.get("stem", ""))


# 只接受单个整数、小数或分数。不能从表达式、多个解或中间步骤中猜最后一个数字。
_SCALAR = re.compile(r"[+-]?(?:\d{1,80}(?:\.\d{0,80}|/\d{1,80})?|\.\d{1,80})")


def scalar(text):
    text = str(text).strip().replace("−", "-").replace("＝", "=").rstrip("。；;").strip()
    text = re.sub(r"^(?:笔记解法参考|答案|答|解)[:：]\s*", "", text)
    if "=" in text:
        lhs, text = text.rsplit("=", 1)
        if not lhs.strip() or any(ch in lhs for ch in "=，,；;或\n<>≤≥≠≈") or _SCALAR.fullmatch(lhs.strip()):
            return None
        text = text.strip()
    if not _SCALAR.fullmatch(text):
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None
