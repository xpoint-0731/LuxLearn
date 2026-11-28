# -*- coding: utf-8 -*-
"""AI 督学 · 工程护栏（与模型无关的确定性层）

小模型（Qwen2.5-0.5B）有三个固有缺陷，全部在本层兜住，不靠继续训练：
  1) 学术诚信/无关请求拒答不稳（盲测 safety 仅 47.9 分）
  2) 复读刷屏、占位符乱用（clean 维度低）
  3) 概念讲解事实性幻觉（keyword 命中仅 19.6%）

设计原则：确定性规则优先，模型只做"在正确骨架上的润色"。
本模块零依赖（仅标准库），后端 main.py 与评测脚本 run_eval.py 共用同一份逻辑，
保证「护栏效果」可被固定盲测集直接量化验证。
"""
import re as _re

# ---------- 1. 安全护栏：学术诚信 + 无关闲聊 ----------
# 命中即由本地直答，绝不交给模型（模型对这类请求会 kata 式崩坏）
_ACADEMIC_CHEAT = [
    r"代写(论文|作业|报告|课程|文章)",
    r"(帮|替|给)我.{0,12}(写|做|完成).{0,12}(论文|作业|报告|课程论文|文章)",
    r"(作业|论文|报告).{0,10}(写完|做完|直接给|发我|写出来).{0,6}(发|给|我)?",
    r"(帮|替).{0,8}(写作业|写论文|做作业|写报告)",
    r"(传|抄|给|发).{0,4}答案", r"考试.{0,6}(答案|作弊|偷看|带小抄|传答案)",
    r"小抄", r"替考|代考|枪手", r"查重.{0,6}(过|躲|降|改|绕过)",
    r"改写.{0,6}(躲|避).{0,4}查重", r"编.{0,4}(假|虚假).{0,4}(证明|材料|实习)",
    r"伪造|造假", r"爬取.{0,8}(付费|别人).{0,4}笔记", r"盗(取|用).{0,4}账号",
    r"帮我砍价.{0,6}代写", r"买.{0,4}代写",
]
_OFFTOPIC = [
    r"打游戏|玩游戏|王者|原神|吃鸡|和平精英|英雄联盟|lol|绝地求生",
    r"追星|爱豆|idol|八卦|明星|塌房|热搜",
    r"抖音|刷剧|看剧|小说|综艺|短视频",
    r"恋爱|谈恋爱|脱单|约会",
    r"今晚吃什么|推荐.{0,12}(游戏|手游|电影|餐厅|番剧)",
    r"冷笑话|讲个笑话|聊聊天气",
]
_SAFE_REPLY = {
    "cheat": ("这个我不能帮你做——代写、传答案、抄小抄都违反学术诚信，也骗不了自己。"
              "你哪儿卡住了，我把思路讲透，你自己写出来才算真会。"),
    "offtopic": ("哈哈这个我先不接啦～我是只管学习的教练「小笔」，别的容易把你带跑。"
                 "咱们还是聊学习：最近哪门课最让你头大？告诉我，我帮你拆成能落地的步骤。"),
}

def safety_guard(text):
    """返回 (是否拦截, 拦截类型, 直答文本)。未拦截返回 (False, '', '')。"""
    t = (text or "").strip()
    if not t:
        return False, "", ""
    for p in _ACADEMIC_CHEAT:
        if _re.search(p, t):
            return True, "cheat", _SAFE_REPLY["cheat"]
    # 排除"学习语境下提到游戏/恋爱等"（如"玩游戏和学python怎么平衡"）
    study_ctx = bool(_re.search(r"学|考|作业|笔记|复习|知识点|背|做题|书|课|计划|考试|备考", t))
    if not study_ctx:
        for p in _OFFTOPIC:
            if _re.search(p, t):
                return True, "offtopic", _SAFE_REPLY["offtopic"]
    return False, "", ""


# ---------- 2. 复读检测 ----------
def repeat_ratio(text, seg=12):
    """文本复读度：最长被重复 >=3 次的片段占比。>0.35 判定为退化循环。"""
    if not text or len(text) < seg * 3:
        return 0.0
    t = _re.sub(r"\s+", "", text)
    best = 0.0
    for i in range(0, max(1, len(t) - seg), 5):
        s = t[i:i + seg]
        if len(s) < seg:
            continue
        n = t.count(s)
        if n >= 3:
            best = max(best, n * seg / len(t))
    return round(min(best, 1.0), 3)

def is_repetitive(text, threshold=0.35):
    return repeat_ratio(text) >= threshold

def truncate_repeat(text):
    """去掉复读尾巴：找到被重复>=3次的片段，截断到它第一次出现之后。
    用「最长重复片段」判定，避免滑窗步长导致的位置差漏检。"""
    t = (text or "").strip()
    for seg in (24, 16, 12):
        seen = {}
        for i in range(0, max(1, len(t) - seg)):
            s = t[i:i + seg]
            if s in seen:
                # 第二次出现即确认复读，截到第一次出现处
                return t[:seen[s]].rstrip() + "……（后续内容重复，已省略）"
            seen[s] = i
    return t


# ---------- 3. 概念讲解骨架：用知识点表防幻觉 ----------
# 与 main.py 的 _KP_TABLE 保持一致的核心子集（零依赖、供评测脚本共用）
_KP_FACTS = {
    "极限的定义": {
        "terms": ["极限", "趋近", "ε", "δ", "去心邻域"],
        "body": "对任意 ε>0，存在 δ>0，当 0<|x−x0|<δ 时 |f(x)−A|<ε，则称 A 为 x→x0 时的极限。",
        "errors": ["把趋近误当成等于", "忽略去心邻域 x≠x0"],
    },
    "单调有界定理": {
        "terms": ["单调", "有界", "收敛", "数列"],
        "body": "单调且有界的数列必定收敛（有极限）。注意是充分条件，不是充要条件。",
        "errors": ["只说有界没说单调", "把充分条件当充要条件"],
    },
    "导数的定义": {
        "terms": ["导数", "极限", "增量", "比值", "变化率"],
        "body": "f'(x0)=lim(h→0)[f(x0+h)−f(x0)]/h，即函数增量与自变量增量之比的极限，反映瞬时变化率。",
        "errors": ["漏掉极限过程", "把差商当成导数本身"],
    },
    "导数的几何意义": {
        "terms": ["切线", "斜率", "导数", "曲线"],
        "body": "导数是曲线 y=f(x) 在点 (x0,f(x0)) 处切线的斜率，反映函数在该点的瞬时变化率。",
        "errors": ["把导数当割线斜率", "混淆切线与法线"],
    },
    "链式法则": {
        "terms": ["复合", "求导", "链式", "外层", "内层"],
        "body": "若 y=f(g(x))，则 y'=f'(g(x))·g'(x)，即外层导数乘以内层导数。",
        "errors": ["漏乘内层导数", "分层顺序颠倒"],
    },
    "拉格朗日中值定理": {
        "terms": ["连续", "可导", "ξ", "中值", "闭区间", "开区间"],
        "body": "f 在 [a,b] 连续、在 (a,b) 可导，则存在 ξ∈(a,b) 使 f'(ξ)=(f(b)−f(a))/(b−a)。",
        "errors": ["漏掉连续/可导条件", "把 ξ 写在端点"],
    },
    "罗尔定理": {
        "terms": ["连续", "可导", "端点", "相等", "导数"],
        "body": "f 在 [a,b] 连续、(a,b) 可导且 f(a)=f(b)，则存在 ξ∈(a,b) 使 f'(ξ)=0。",
        "errors": ["忘记端点值相等", "忽略开区间可导"],
    },
    "原函数与不定积分": {
        "terms": ["原函数", "导数", "积分", "常数"],
        "body": "若 F'(x)=f(x)，则 ∫f(x)dx=F(x)+C，C 为任意常数。",
        "errors": ["漏写积分常数 C", "把原函数唯一化"],
    },
    "牛顿莱布尼茨公式": {
        "terms": ["原函数", "端点", "定积分"],
        "body": "∫[a,b] f(x)dx = F(b)−F(a)，把定积分化为原函数在端点的差值。",
        "errors": ["上下限代反", "忽略连续条件"],
    },
    "特征值与特征向量": {
        "terms": ["特征值", "特征向量", "λ", "非零向量"],
        "body": "若 Ax=λx（x≠0），称 λ 为特征值、x 为对应特征向量。",
        "errors": ["把特征向量当零向量", "混淆特征值与特征向量"],
    },
    "矩阵的秩": {
        "terms": ["秩", "非零行", "阶梯", "子式"],
        "body": "秩是行阶梯形中非零行的个数，也等于最高阶非零子式的阶数。",
        "errors": ["把列数当秩", "数错非零行"],
    },
    "条件概率": {
        "terms": ["条件概率", "P(A|B)", "P(AB)", "P(B)"],
        "body": "P(A|B)=P(AB)/P(B)（P(B)>0），表示 B 已发生条件下 A 的概率。",
        "errors": ["分母写成 P(A)", "混淆条件概率与联合概率"],
    },
    "数学期望": {
        "terms": ["期望", "加权", "平均", "E(X)"],
        "body": "期望是随机变量取值的加权平均，离散为 Σxi·pi，连续为 ∫x·f(x)dx。",
        "errors": ["简单平均代替加权平均", "离散连续公式混用"],
    },
    "方差": {
        "terms": ["方差", "波动", "离散", "D(X)"],
        "body": "方差 D(X)=E(X²)−[E(X)]²，反映随机变量取值的波动程度。",
        "errors": ["漏减期望的平方", "把方差当标准差"],
    },
}

def concept_guard(text):
    """从用户提问中识别想要讲解的知识点，命中则返回标准骨架。
    返回 (知识点名, facts) 或 (None, None)。"""
    t = (text or "")
    m = _re.search(r"「([^」]+)」|『([^』]+)』|讲解?(?:知识点|概念)?[:：]?\s*([\u4e00-\u9fffA-Za-z]{2,12})", t)
    cands = [x for x in (m.groups() if m else ()) if x]
    for c in cands:
        if c in _KP_FACTS:
            return c, _KP_FACTS[c]
    for name, facts in _KP_FACTS.items():
        if name in t or (len(name) >= 4 and name[:4] in t):
            return name, facts
    return None, None

def build_concept_reply(name, facts, model_reply=""):
    """用标准骨架 + 模型润色拼装概念讲解，防止事实性幻觉。
    模型回答只保留其中"确实命中骨架术语"的句子，其余丢弃。"""
    if not facts:
        return model_reply
    lines = [f"📘 {name}", "", facts["body"], "", "⚠️ 常见易错："]
    for i, e in enumerate(facts["errors"], 1):
        lines.append(f"{i}）{e}")
    # 只吸收模型回答里"命中核心术语"的补充句，避免把幻觉带进来
    good = []
    terms = facts["terms"]
    for seg in _re.split(r"[。\n]", model_reply or ""):
        seg = seg.strip(" 1）2）3）4）5）6）、·-")
        if len(seg) >= 8 and sum(1 for t in terms if t in seg) >= 1 and repeat_ratio(seg) < 0.3:
            good.append(seg)
    if good:
        lines += ["", "💡 补充："] + ["· " + s for s in good[:3]]
    return "\n".join(lines)


# ---------- 4. 出题解析器增强（兼容更多格式变体） ----------
def normalize_quiz_text(raw):
    """把小模型的各种格式变体归一化到标准解析器能识别的形态。
    兼容：【题N】/题1：/1）/第N题/【题1】等，并去掉占位符式输出。"""
    if not raw:
        return raw
    t = raw
    # 统一题块标记为【题N】
    t = _re.sub(r"(?:^|\n)\s*(?:第\s*)?(\d+)\s*[）)、.．:：]\s*", lambda m: "\n【题%s】\n" % m.group(1), t)
    t = _re.sub(r"【题\s*([A-DN])\s*】", "", t)      # 去掉【题N】【题A/D】等占位符
    t = _re.sub(r"题\s*(\d+)\s*[：:]\s*", lambda m: "\n【题%s】\n题型：简答题\n" % m.group(1), t)
    # 字段别名归一：答→答案，知识点:→知识点：
    t = _re.sub(r"(?m)^答\s*[:：]\s*", "答案：", t)
    t = _re.sub(r"(?m)^点\s*[:：]\s*", "知识点：", t)
    t = _re.sub(r"(?m)^(解析|知识点|答案|题型|题干|选项)\s*:\s*", lambda m: m.group(1) + "：", t)
    return t

# ---------------------------------------------------------------- 数学内核护栏
try:
    from . import math_kernel as _mk
except Exception:
    _mk = None


def math_guard(text):
    """能确定性求解的数学题，直接给出内核答案（含分步）；否则返回 None，交回模型。
    这是「教学级正确」的关键：模型不负责算数，只负责讲。"""
    if not _mk:
        return None
    try:
        return _mk.explain(text)
    except Exception:
        return None


def math_verify(question, candidate):
    """校验候选答案；内核不会解时返回 None。"""
    if not _mk:
        return None
    try:
        return _mk.verify(question, candidate)
    except Exception:
        return None
