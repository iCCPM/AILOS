"""ALG-QUAD chain draft item bank — AI 草案，待 owner 人工评审后发布。

Authority / process:
- CONTENT_STRATEGY §6 最小内容包：每节点 ≥10 客观题 + ≥2 解答骨架。
- DOMAIN_MODEL §2.4「修改：内容治理；AI 仅草案」——本模块是草案载体，
  **不自动入库、不可被 ItemSelector 选中**；评审通过后逐条走
  ContentPipeline.run_to_publish（九步流水线 + QA 门）才发布。
- 覆盖 ALG-QUAD 全部 9 个 L4 ×（10 客观 + 2 解答骨架）= 108 条。

字段：l4（挂点）、competency（Bloom）、kind（mc/open）、stem、options、answer、
explanation。渲染为 Paste 文本格式（与 pipeline._parse_simple 对齐）供流水线消费。
"""

from __future__ import annotations

from typing import Any

DraftItem = dict[str, Any]

ALG_QUAD_L2_ID = "ALG-QUAD"

ALG_QUAD_DRAFT_ITEMS: list[DraftItem] = [
    # ---------------- ALG-QUAD-L4-concept 概念与一般形式（understand） ----------------
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "下列方程中，属于一元二次方程的是",
     "options": {"A": "x+2y=1", "B": "x²-3x=0", "C": "1/x+x=2", "D": "x³-x=1"},
     "answer": "B", "explanation": "只含一个未知数、最高次为 2 的整式方程；A 二元，C 分式，D 三次。"},  # noqa: E501
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "方程 3x²=5x-1 化为一般形式后，二次项系数、一次项系数、常数项分别是",
     "options": {"A": "3，5，-1", "B": "3，-5，1", "C": "3，5，1", "D": "-3，5，-1"},
     "answer": "B", "explanation": "移项得 3x²-5x+1=0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "若 (m-1)x²+2x-3=0 是关于 x 的一元二次方程，则 m 满足",
     "options": {"A": "m≠1", "B": "m>1", "C": "m=1", "D": "m≠0"},
     "answer": "A", "explanation": "二次项系数 m-1≠0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "recall", "kind": "mc",
     "stem": "一元二次方程一般形式 ax²+bx+c=0 中必须满足的条件是",
     "options": {"A": "b≠0", "B": "c≠0", "C": "a≠0", "D": "b²-4ac>0"},
     "answer": "C", "explanation": "a=0 时退化为一次方程。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "apply", "kind": "mc",
     "stem": "方程 x²=4x 的一般形式是",
     "options": {"A": "x²+4x=0", "B": "x²-4x=0", "C": "x=4", "D": "x-4=0"},
     "answer": "B", "explanation": "移项，不能两边约去 x（会丢根 x=0）。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "关于 x 的方程 (k+2)x²+kx-1=0 是一元二次方程，则 k 的取值是",
     "options": {"A": "k≠-2", "B": "k≠0", "C": "k>-2", "D": "k≠2"},
     "answer": "A", "explanation": "k+2≠0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "apply", "kind": "mc",
     "stem": "把 2x(x-1)=3 化为一般形式，正确的是",
     "options": {"A": "2x²-x-3=0", "B": "2x²-2x-3=0", "C": "2x²-2x+3=0", "D": "x²-x-3=0"},
     "answer": "B", "explanation": "展开 2x²-2x=3，移项得 2x²-2x-3=0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "方程 5x²-1=4x 化为一般形式后，一次项系数是",
     "options": {"A": "4", "B": "-4", "C": "5", "D": "-1"},
     "answer": "B", "explanation": "5x²-4x-1=0，一次项系数 -4。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "understand", "kind": "mc",
     "stem": "若方程 ax²+bx+c=0 中 a=0 且 b≠0，则它是",
     "options": {"A": "一元二次方程", "B": "一元一次方程", "C": "二元一次方程", "D": "不是方程"},
     "answer": "B", "explanation": "退化为 bx+c=0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "analyze", "kind": "mc",
     "stem": "方程 x²+1/x=3 是不是一元二次方程？",
     "options": {"A": "是", "B": "不是，它不是整式方程", "C": "化简后是", "D": "无法判断"},
     "answer": "B", "explanation": "含 1/x，是分式方程，不满足整式方程前提。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "apply", "kind": "open",
     "stem": "把方程 (x+2)²=3x+7 化为一般形式，并指出二次项、一次项系数与常数项。",
     "options": None,
     "answer": "x²+x-3=0；a=1，b=1，c=-3",
     "explanation": "骨架：展开 x²+4x+4=3x+7 → 移项合并 x²+x-3=0。"},
    {"l4": "ALG-QUAD-L4-concept", "competency": "analyze", "kind": "open",
     "stem": "已知关于 x 的方程 (m²-1)x²+(m-1)x+2=0，m 为何值时它是一元二次方程？m 为何值时它是一元一次方程？",  # noqa: E501
     "options": None,
     "answer": "m≠±1 时为一元二次方程；m=-1 时为一元一次方程",
     "explanation": "骨架：二次要求 m²-1≠0；一次要求 m²-1=0 且 m-1≠0，即 m=-1。"},

    # ---------------- ALG-QUAD-L4-complete-square 配方法（apply） ----------------
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "用配方法解 x²+6x+5=0，配方后得到",
     "options": {"A": "(x+3)²=4", "B": "(x+3)²=9", "C": "(x+6)²=4", "D": "(x+3)²=14"},
     "answer": "A", "explanation": "x²+6x=-5 → x²+6x+9=4。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-4x+1=0 配方后得到",
     "options": {"A": "(x-2)²=3", "B": "(x-2)²=5", "C": "(x-4)²=15", "D": "(x+2)²=3"},
     "answer": "A", "explanation": "x²-4x+4=3。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "用配方法解得 x²-2x-1=0 的根是",
     "options": {"A": "1±√2", "B": "-1±√2", "C": "2±√2", "D": "1±√3"},
     "answer": "A", "explanation": "(x-1)²=2 → x=1±√2。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "understand", "kind": "mc",
     "stem": "用配方法解 2x²+4x-6=0，第一步应先把方程化为",
     "options": {"A": "x²+4x-3=0", "B": "x²+2x-3=0", "C": "x²+2x-6=0", "D": "2x²+2x-3=0"},
     "answer": "B", "explanation": "二次项系数化 1：两边同除以 2。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "用配方法求 x²+8x 的最小值，正确的是",
     "options": {"A": "-4", "B": "-16", "C": "0", "D": "16"},
     "answer": "B", "explanation": "(x+4)²-16 ≥ -16。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "recall", "kind": "mc",
     "stem": "x²-10x+□ 是完全平方式，则 □=",
     "options": {"A": "5", "B": "10", "C": "25", "D": "100"},
     "answer": "C", "explanation": "(10/2)²=25。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "配方法解 x²+3x-4=0，得 (x+3/2)²=",
     "options": {"A": "25/4", "B": "7/4", "C": "4", "D": "9/4"},
     "answer": "A", "explanation": "x²+3x=4 → 加 (3/2)²=9/4 → 4+9/4=25/4。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "analyze", "kind": "mc",
     "stem": "用配方法考察 x²-6x+10 的值，结论是",
     "options": {"A": "恒为正数", "B": "恒为负数", "C": "可以等于零", "D": "符号不确定"},
     "answer": "A", "explanation": "(x-3)²+1 ≥ 1 > 0。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "mc",
     "stem": "配方法解 3x²-6x+1=0，配方后得 (x-1)²=",
     "options": {"A": "2/3", "B": "1/3", "C": "2", "D": "4/3"},
     "answer": "A", "explanation": "除以 3：x²-2x=-1/3 → (x-1)²=2/3。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "understand", "kind": "mc",
     "stem": "对方程 x²+bx+c=0 配方，得到 (x+b/2)²=",
     "options": {"A": "b²/4-c", "B": "b²/4+c", "C": "c-b²/4", "D": "b²-4c"},
     "answer": "A", "explanation": "移项后两边加 (b/2)²：x²+bx+b²/4=b²/4-c。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "apply", "kind": "open",
     "stem": "用配方法解方程 x²-4x-5=0。",
     "options": None,
     "answer": "x=5 或 x=-1",
     "explanation": "骨架：移项 x²-4x=5 → 配方 (x-2)²=9 → x-2=±3。"},
    {"l4": "ALG-QUAD-L4-complete-square", "competency": "analyze", "kind": "open",
     "stem": "用配方法求代数式 2x²-8x+3 的最小值，并说明取到最小值时 x 的值。",
     "options": None,
     "answer": "最小值 -5，此时 x=2",
     "explanation": "骨架：2(x²-4x)+3=2(x-2)²-5；平方项 ≥0，x=2 时取 -5。"},
]

ALG_QUAD_DRAFT_ITEMS += [
    # ---------------- ALG-QUAD-L4-formula 公式法（apply） ----------------
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "mc",
     "stem": "用公式法解 x²-3x+2=0，根是",
     "options": {"A": "x=1 或 x=2", "B": "x=-1 或 x=-2", "C": "x=1 或 x=-2", "D": "x=-1 或 x=2"},
     "answer": "A", "explanation": "Δ=9-8=1，x=(3±1)/2。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "understand", "kind": "mc",
     "stem": "用公式法解一元二次方程时，第一步应当",
     "options": {"A": "直接代入公式", "B": "计算判别式 Δ=b²-4ac", "C": "配方", "D": "移项"},
     "answer": "B", "explanation": "先算 Δ 判断根的情况，再决定是否代入。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "mc",
     "stem": "用公式法解 2x²-7x+3=0，根是",
     "options": {"A": "x=3 或 x=1/2", "B": "x=-3 或 x=-1/2", "C": "x=2 或 x=3", "D": "x=7/4"},
     "answer": "A", "explanation": "Δ=49-24=25，x=(7±5)/4。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "analyze", "kind": "mc",
     "stem": "对方程 x²+2x+5=0 使用公式法时，正确的判断是",
     "options": {"A": "Δ=-16<0，无实数根", "B": "有两个相等实根", "C": "有两个不等实根", "D": "只有一个实根"},  # noqa: E501
     "answer": "A", "explanation": "Δ=4-20=-16。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "recall", "kind": "mc",
     "stem": "一元二次方程 ax²+bx+c=0（a≠0，Δ≥0）的求根公式是",
     "options": {"A": "x=(-b±√(b²-4ac))/2a", "B": "x=(b±√(b²-4ac))/2a", "C": "x=(-b±√Δ)/a", "D": "x=(-b±√(b²+4ac))/2a"},  # noqa: E501
     "answer": "A", "explanation": "标准求根公式。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "mc",
     "stem": "用公式法解 x²-2√2x+2=0，根是",
     "options": {"A": "x=√2（两个相等实根）", "B": "x=±√2", "C": "无实根", "D": "x=2"},
     "answer": "A", "explanation": "Δ=8-8=0，x=2√2/2=√2。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-4x+2=0 的根是",
     "options": {"A": "2±√2", "B": "4±2√2", "C": "2±√6", "D": "1±√2"},
     "answer": "A", "explanation": "Δ=16-8=8，x=(4±2√2)/2=2±√2。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "understand", "kind": "mc",
     "stem": "用公式法解 x²+5x+3=0 得到 x=(-5±√13)/2，其中 13 来自",
     "options": {"A": "b²+4ac=25+12", "B": "b²-4ac=25-12", "C": "b²-2ac=25-6", "D": "4ac-b²=12-25"},
     "answer": "B", "explanation": "Δ=b²-4ac=25-12=13。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "analyze", "kind": "mc",
     "stem": "若方程 x²-2x+k=0 有两个相等实根，则用公式法时 k=",
     "options": {"A": "1", "B": "-1", "C": "4", "D": "0"},
     "answer": "A", "explanation": "Δ=4-4k=0 → k=1。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "mc",
     "stem": "用公式法解 3x²=2x+1，应先把方程化为",
     "options": {"A": "3x²-2x-1=0", "B": "3x²+2x+1=0", "C": "3x²-2x+1=0", "D": "3x²-2x=0"},
     "answer": "A", "explanation": "公式法要求一般形式；解得 x=1 或 x=-1/3。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "apply", "kind": "open",
     "stem": "用公式法解方程 x²-2x-3=0。",
     "options": None,
     "answer": "x=3 或 x=-1",
     "explanation": "骨架：a=1，b=-2，c=-3；Δ=4+12=16；x=(2±4)/2。"},
    {"l4": "ALG-QUAD-L4-formula", "competency": "analyze", "kind": "open",
     "stem": "用公式法解 2x²+3x-2=0，并把根代入原方程验算。",
     "options": None,
     "answer": "x=1/2 或 x=-2",
     "explanation": "骨架：Δ=9+16=25；x=(-3±5)/4；分别代入左边得 0。"},

    # ---------------- ALG-QUAD-L4-factor 因式分解法（apply） ----------------
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-5x+6=0 因式分解后为",
     "options": {"A": "(x-2)(x-3)=0", "B": "(x+2)(x+3)=0", "C": "(x-1)(x-6)=0", "D": "(x-2)(x+3)=0"},  # noqa: E501
     "answer": "A", "explanation": "十字相乘：-2 与 -3 之和 -5、之积 6。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "analyze", "kind": "mc",
     "stem": "用因式分解法解 x(x-2)=3x，正确的第一步是",
     "options": {"A": "两边同除以 x", "B": "移项得 x²-5x=0 再提公因式", "C": "直接开平方", "D": "两边同加 3x"},  # noqa: E501
     "answer": "B", "explanation": "除以 x 会丢根 x=0；应移项后分解 x(x-5)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "方程 x²+x=0 的根是",
     "options": {"A": "x=0 或 x=-1", "B": "x=0 或 x=1", "C": "x=1 或 x=-1", "D": "无实根"},
     "answer": "A", "explanation": "x(x+1)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "analyze", "kind": "mc",
     "stem": "解 (x-1)(x+3)=5，正确的做法是",
     "options": {"A": "x-1=5 或 x+3=5", "B": "展开化为一般形式后再分解", "C": "直接开平方", "D": "无法用分解法"},  # noqa: E501
     "answer": "B", "explanation": "右边非 0 不能拆因子；展开 x²+2x-8=0 → (x+4)(x-2)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "用因式分解法解 2x²-8x=0，根是",
     "options": {"A": "x=0 或 x=4", "B": "x=0 或 x=-4", "C": "x=2 或 x=4", "D": "x=4"},
     "answer": "A", "explanation": "2x(x-4)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-9=0 的根是",
     "options": {"A": "x=3 或 x=-3", "B": "x=9", "C": "x=3", "D": "x=±9"},
     "answer": "A", "explanation": "平方差 (x+3)(x-3)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "recall", "kind": "mc",
     "stem": "用十字相乘法分解 x²+7x+12 得",
     "options": {"A": "(x+3)(x+4)", "B": "(x+2)(x+6)", "C": "(x+1)(x+12)", "D": "(x-3)(x-4)"},
     "answer": "A", "explanation": "3+4=7，3×4=12。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "analyze", "kind": "mc",
     "stem": "解 (x-2)²=3(x-2)，正确的做法是",
     "options": {"A": "两边同除以 (x-2)", "B": "移项提公因式得 (x-2)(x-5)=0", "C": "直接开平方", "D": "展开后配方"},  # noqa: E501
     "answer": "B", "explanation": "约去 (x-2) 会丢根 x=2；根为 x=2 或 x=5。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-2x-15=0 的根是",
     "options": {"A": "x=5 或 x=-3", "B": "x=-5 或 x=3", "C": "x=5 或 x=3", "D": "x=-5 或 x=-3"},
     "answer": "A", "explanation": "(x-5)(x+3)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "mc",
     "stem": "用因式分解法解 3x²+5x-2=0，根是",
     "options": {"A": "x=1/3 或 x=-2", "B": "x=-1/3 或 x=2", "C": "x=3 或 x=-2", "D": "x=1 或 x=-2"},  # noqa: E501
     "answer": "A", "explanation": "(3x-1)(x+2)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "apply", "kind": "open",
     "stem": "用因式分解法解方程 x²-7x+10=0。",
     "options": None,
     "answer": "x=2 或 x=5",
     "explanation": "骨架：十字相乘 (x-2)(x-5)=0。"},
    {"l4": "ALG-QUAD-L4-factor", "competency": "analyze", "kind": "open",
     "stem": "解方程 x²=4x+5，并说明为什么不能把 x²=4x 两边直接约去 x 来求解。",
     "options": None,
     "answer": "x=5 或 x=-1；约去 x 会丢失 x=0 这类根",
     "explanation": "骨架：移项 x²-4x-5=0 → (x-5)(x+1)=0；约分只在 x≠0 时成立，会丢根。"},
]

ALG_QUAD_DRAFT_ITEMS += [
    # ---------------- ALG-QUAD-L4-disc 判别式（analyze） ----------------
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "不解方程，判断 x²+3x+4=0 的根的情况",
     "options": {"A": "两个不相等实根", "B": "两个相等实根", "C": "无实数根", "D": "只有一个实根"},
     "answer": "C", "explanation": "Δ=9-16=-7<0。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "apply", "kind": "mc",
     "stem": "方程 x²-4x+4=0 的根的情况是",
     "options": {"A": "两个相等实根 x=2", "B": "无实数根", "C": "两个不等实根", "D": "没有实根且无法配方"},  # noqa: E501
     "answer": "A", "explanation": "Δ=16-16=0。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "若 x²+kx+9=0 有两个相等实根，则 k=",
     "options": {"A": "±6", "B": "6", "C": "±3", "D": "9"},
     "answer": "A", "explanation": "Δ=k²-36=0。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "apply", "kind": "mc",
     "stem": "方程 2x²-3x+1=0 的判别式 Δ=",
     "options": {"A": "1", "B": "17", "C": "-1", "D": "7"},
     "answer": "A", "explanation": "Δ=9-8=1。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "若关于 x 的方程 x²-2x+m=0 有实数根，则 m 的取值范围是",
     "options": {"A": "m≤1", "B": "m<1", "C": "m≥1", "D": "m≤-1"},
     "answer": "A", "explanation": "Δ=4-4m≥0 → m≤1。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "understand", "kind": "mc",
     "stem": "若一元二次方程的判别式 Δ>0，则方程",
     "options": {"A": "必有两个不相等的实数根", "B": "可能无实根", "C": "有两个相等实根", "D": "无法判断"},  # noqa: E501
     "answer": "A", "explanation": "Δ>0 与两不等实根等价。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "关于 x 的方程 kx²-2x+1=0（k≠0）无实数根，则 k 的取值范围是",
     "options": {"A": "k>1", "B": "k<1", "C": "k≥1", "D": "k>0"},
     "answer": "A", "explanation": "Δ=4-4k<0 → k>1。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "apply", "kind": "mc",
     "stem": "判断 x²+x+1=0 根的情况，依据是",
     "options": {"A": "Δ=1-4=-3<0，无实根", "B": "系数都是正数所以有两根", "C": "常数项为正所以无根", "D": "无法判断"},  # noqa: E501
     "answer": "A", "explanation": "判别式符号决定根的情况，与系数正负无直接对应。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "若方程 x²+bx+4=0 的判别式为 0，则 b=",
     "options": {"A": "±4", "B": "4", "C": "±2", "D": "16"},
     "answer": "A", "explanation": "Δ=b²-16=0。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "mc",
     "stem": "已知方程 x²-3x+k=0 的一个根是 1，则 k 与判别式分别为",
     "options": {"A": "k=2，Δ=1", "B": "k=-2，Δ=17", "C": "k=1，Δ=5", "D": "k=3，Δ=-3"},
     "answer": "A", "explanation": "代入 x=1：1-3+k=0 → k=2；Δ=9-8=1。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "apply", "kind": "open",
     "stem": "不解方程，判断 2x²-4x+3=0 的根的情况，并写出依据。",
     "options": None,
     "answer": "无实数根；Δ=16-24=-8<0",
     "explanation": "骨架：算 Δ=b²-4ac，由符号下结论。"},
    {"l4": "ALG-QUAD-L4-disc", "competency": "analyze", "kind": "open",
     "stem": "m 为何值时，方程 (m-1)x²+2x+1=0 有两个不相等的实数根？",
     "options": None,
     "answer": "m<2 且 m≠1",
     "explanation": "骨架：需二次项 m-1≠0 且 Δ=4-4(m-1)>0，解得 m<2 且 m≠1。"},

    # ---------------- ALG-QUAD-L4-vieta 根与系数关系（analyze） ----------------
    {"l4": "ALG-QUAD-L4-vieta", "competency": "recall", "kind": "mc",
     "stem": "方程 x²-5x+6=0 的两根之和是",
     "options": {"A": "5", "B": "-5", "C": "6", "D": "-6"},
     "answer": "A", "explanation": "x₁+x₂=-b/a=5。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "recall", "kind": "mc",
     "stem": "方程 x²-5x+6=0 的两根之积是",
     "options": {"A": "6", "B": "5", "C": "-6", "D": "-5"},
     "answer": "A", "explanation": "x₁x₂=c/a=6。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "apply", "kind": "mc",
     "stem": "若 x₁、x₂ 是 x²+3x-4=0 的两根，则 x₁+x₂=",
     "options": {"A": "-3", "B": "3", "C": "-4", "D": "4"},
     "answer": "A", "explanation": "-b/a=-3。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "apply", "kind": "mc",
     "stem": "同上题，x₁x₂=",
     "options": {"A": "-4", "B": "4", "C": "3", "D": "-3"},
     "answer": "A", "explanation": "c/a=-4。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "mc",
     "stem": "已知 x=2 是方程 x²+kx-6=0 的一个根，则另一个根是",
     "options": {"A": "-3", "B": "3", "C": "-2", "D": "6"},
     "answer": "A", "explanation": "积为 -6：2·x₂=-6 → x₂=-3。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "apply", "kind": "mc",
     "stem": "两根之和为 7、之积为 12 的一元二次方程可以是",
     "options": {"A": "x²-7x+12=0", "B": "x²+7x+12=0", "C": "x²-12x+7=0", "D": "x²+7x-12=0"},
     "answer": "A", "explanation": "x²-(和)x+(积)=0。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "mc",
     "stem": "设 x₁、x₂ 是 x²-4x+1=0 的两根，则 x₁²+x₂²=",
     "options": {"A": "14", "B": "16", "C": "12", "D": "18"},
     "answer": "A", "explanation": "(x₁+x₂)²-2x₁x₂=16-2=14。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "mc",
     "stem": "设 x₁、x₂ 是 x²-5x+2=0 的两根，则 1/x₁+1/x₂=",
     "options": {"A": "5/2", "B": "2/5", "C": "-5/2", "D": "5"},
     "answer": "A", "explanation": "(x₁+x₂)/(x₁x₂)=5/2。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "mc",
     "stem": "若 x²+mx+n=0 的两根互为相反数，则必有",
     "options": {"A": "m=0", "B": "n=0", "C": "m=n", "D": "m=1"},
     "answer": "A", "explanation": "互为相反数 ⇔ 和为 0 ⇔ -m=0。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "mc",
     "stem": "方程 x²+bx+c=0 的两根均为正数，必须满足的条件组合是",
     "options": {"A": "和>0 且积>0（且 Δ≥0）", "B": "积>0 即可", "C": "和>0 即可", "D": "Δ>0 即可"},
     "answer": "A", "explanation": "同号靠积>0，同为正靠和>0，实根靠 Δ≥0。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "open",
     "stem": "设 x₁、x₂ 是 x²-3x-1=0 的两根，求 x₁²+x₂² 与 |x₁-x₂| 的值。",
     "options": None,
     "answer": "x₁²+x₂²=11；|x₁-x₂|=√13",
     "explanation": "骨架：和 3、积 -1；平方和=9+2=11；差的绝对值=√(9+4)=√13。"},
    {"l4": "ALG-QUAD-L4-vieta", "competency": "analyze", "kind": "open",
     "stem": "已知关于 x 的方程 x²-6x+k=0 的一个根是另一个根的 2 倍，求 k 的值。",
     "options": None,
     "answer": "k=8",
     "explanation": "骨架：设根为 a、2a；和 3a=6 → a=2；积 2a²=k → k=8。"},
]

ALG_QUAD_DRAFT_ITEMS += [
    # ---------------- ALG-QUAD-L4-graph 与二次函数图象交点（understand/apply） ----------------
    {"l4": "ALG-QUAD-L4-graph", "competency": "understand", "kind": "mc",
     "stem": "抛物线 y=x²-3x+2 与 x 轴交点的横坐标，就是方程 x²-3x+2=0 的根，即",
     "options": {"A": "x=1 或 x=2", "B": "x=-1 或 x=-2", "C": "x=0 或 x=2", "D": "x=1 或 x=3"},
     "answer": "A", "explanation": "交点横坐标 ⇔ 对应方程的根。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "understand", "kind": "mc",
     "stem": "抛物线 y=ax²+bx+c 与 x 轴无交点，等价于对应一元二次方程",
     "options": {"A": "Δ<0，无实根", "B": "Δ=0", "C": "Δ>0", "D": "有两个不等实根"},
     "answer": "A", "explanation": "无交点 ⇔ 无实根 ⇔ Δ<0。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "apply", "kind": "mc",
     "stem": "抛物线 y=x²-2x-3 与 x 轴的交点坐标是",
     "options": {"A": "(3,0) 和 (-1,0)", "B": "(-3,0) 和 (1,0)", "C": "(0,-3)", "D": "(1,0) 和 (3,0)"},  # noqa: E501
     "answer": "A", "explanation": "解 x²-2x-3=0 得 x=3 或 -1。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "understand", "kind": "mc",
     "stem": "抛物线与 x 轴只有一个公共点（相切），则对应方程的判别式",
     "options": {"A": "Δ=0", "B": "Δ>0", "C": "Δ<0", "D": "无法确定"},
     "answer": "A", "explanation": "相切 ⇔ 两等根 ⇔ Δ=0。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "analyze", "kind": "mc",
     "stem": "函数 y=x²+bx+c 的图象与 x 轴交于 (1,0) 和 (3,0)，则 b=",
     "options": {"A": "-4", "B": "4", "C": "3", "D": "-3"},
     "answer": "A", "explanation": "根之和 1+3=4=-b。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "analyze", "kind": "mc",
     "stem": "同上题条件，c=",
     "options": {"A": "3", "B": "-3", "C": "4", "D": "1"},
     "answer": "A", "explanation": "根之积 1×3=3=c。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "understand", "kind": "mc",
     "stem": "方程 x²-2x+1=0 用图象语言描述，抛物线 y=x²-2x+1 与 x 轴",
     "options": {"A": "相切于点 (1,0)", "B": "有两个交点", "C": "无交点", "D": "经过原点"},
     "answer": "A", "explanation": "Δ=0，顶点 (1,0) 在 x 轴上。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "analyze", "kind": "mc",
     "stem": "若抛物线开口向上且顶点在 x 轴下方，则对应一元二次方程",
     "options": {"A": "有两个不相等实根", "B": "无实根", "C": "有两个相等实根", "D": "无法判断"},
     "answer": "A", "explanation": "开口向上且顶点纵坐标<0，必与 x 轴两交点。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "recall", "kind": "mc",
     "stem": "抛物线 y=ax²+bx+c 与 y 轴交点的纵坐标等于",
     "options": {"A": "c", "B": "a", "C": "b", "D": "Δ"},
     "answer": "A", "explanation": "x=0 时 y=c。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "analyze", "kind": "mc",
     "stem": "已知 y=x²-4x+5 的顶点是 (2,1)，开口向上，则方程 x²-4x+5=0",
     "options": {"A": "无实数根", "B": "有两个相等实根", "C": "有两个不等实根", "D": "有一个实根"},
     "answer": "A", "explanation": "顶点在 x 轴上方且开口向上，图象与 x 轴无交点。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "apply", "kind": "open",
     "stem": "利用二次函数图象说明方程 x²-2x-3=0 的根，并写出抛物线与 x 轴的交点坐标。",
     "options": None,
     "answer": "交点为 (3,0) 与 (-1,0)，方程的根为 x=3 或 x=-1",
     "explanation": "骨架：交点横坐标即根；解方程或看图象得两交点。"},
    {"l4": "ALG-QUAD-L4-graph", "competency": "analyze", "kind": "open",
     "stem": "已知抛物线 y=x²+bx+c 与 x 轴交于 (-1,0)、(4,0)，求该抛物线的解析式。",
     "options": None,
     "answer": "y=x²-3x-4",
     "explanation": "骨架：交点式 y=(x+1)(x-4)，展开得 x²-3x-4。"},

    # ---------------- ALG-QUAD-L4-word 应用题建模（apply） ----------------
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "两个连续正整数之积为 72，设较小数为 x，列方程为",
     "options": {"A": "x(x+1)=72", "B": "x(x-1)=72", "C": "x+(x+1)=72", "D": "x²=72"},
     "answer": "A", "explanation": "连续整数差 1，积的关系直接建方程。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "矩形的长比宽多 2m，面积为 48m²，设宽为 x m，列方程为",
     "options": {"A": "x(x+2)=48", "B": "2(x+x+2)=48", "C": "x²+2=48", "D": "x(x-2)=48"},
     "answer": "A", "explanation": "长为 x+2，面积=长×宽。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "某商品原价 100 元，连续两次降价（每次降幅相同）后为 81 元，设每次降价的百分率为 x，列方程为",  # noqa: E501
     "options": {"A": "100(1-x)²=81", "B": "100(1-x)=81", "C": "81(1+x)²=100", "D": "100-2x=81"},
     "answer": "A", "explanation": "复利式下降模型：两次乘 (1-x)。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "某厂产值两年内从 200 万元增加到 242 万元，设年平均增长率为 x，列方程为",
     "options": {"A": "200(1+x)²=242", "B": "200(1+2x)=242", "C": "242(1-x)²=200", "D": "200+2x=242"},  # noqa: E501
     "answer": "A", "explanation": "两年复合增长模型。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "analyze", "kind": "mc",
     "stem": "同上题条件，年平均增长率 x=",
     "options": {"A": "10%", "B": "20%", "C": "21%", "D": "5%"},
     "answer": "A", "explanation": "(1+x)²=1.21 → 1+x=1.1（负根舍去）。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "用 22m 长的篱笆一面靠墙围矩形花园，面积 60m²，设垂直于墙的边长为 x m，列方程为",
     "options": {"A": "x(22-2x)=60", "B": "x(22-x)=60", "C": "2x+22=60", "D": "x(11-x)=60"},
     "answer": "A", "explanation": "平行墙的边为 22-2x。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "毕业班同学互赠照片（每两人互赠一张），共送出 90 张，设全班 x 人，列方程为",
     "options": {"A": "x(x-1)=90", "B": "x(x-1)/2=90", "C": "x²=90", "D": "2x=90"},
     "answer": "A", "explanation": "每人送出 x-1 张，互赠计方向，共 x(x-1) 张。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "analyze", "kind": "mc",
     "stem": "同上题条件，全班人数为",
     "options": {"A": "10", "B": "9", "C": "45", "D": "11"},
     "answer": "A", "explanation": "x²-x-90=0 → (x-10)(x+9)=0，负根舍去。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "mc",
     "stem": "一个正数与它的倒数之和等于 5/2，设这个数为 x，化为整式方程为",
     "options": {"A": "2x²-5x+2=0", "B": "x²-5x+2=0", "C": "2x²+5x+2=0", "D": "x²+5/2x+1=0"},
     "answer": "A", "explanation": "x+1/x=5/2，两边乘 2x 整理。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "analyze", "kind": "mc",
     "stem": "同上题条件，这个数是",
     "options": {"A": "2 或 1/2", "B": "1", "C": "5/2", "D": "2"},
     "answer": "A", "explanation": "(2x-1)(x-2)=0 → x=1/2 或 2，均合题意。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "apply", "kind": "open",
     "stem": "一块矩形菜地长 10m、宽 8m，四周修建等宽小路后，中间种植面积恰为 48m²，求小路宽。",
     "options": None,
     "answer": "小路宽 1m",
     "explanation": "骨架：设路宽 x，(10-2x)(8-2x)=48 → x²-9x+8=0 → x=1 或 8，x=8 不合题意舍去。"},
    {"l4": "ALG-QUAD-L4-word", "competency": "analyze", "kind": "open",
     "stem": "某厂一月份产值 50 万元，第一季度总产值 182 万元，求二、三月份产值的月平均增长率。",
     "options": None,
     "answer": "月平均增长率 20%",
     "explanation": "骨架：50+50(1+x)+50(1+x)²=182；令 y=1+x 得 y²+y-2.64=0，Δ=11.56，y=1.2（负根舍），x=0.2。"},  # noqa: E501
    # ---------------- ALG-QUAD-L4-mixed 综合题（analyze） ----------------
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "已知 x²-3x+1=0，则 x+1/x=",
     "options": {"A": "3", "B": "-3", "C": "1", "D": "√5"},
     "answer": "A", "explanation": "x≠0，两边除以 x：x-3+1/x=0。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "同上题条件，x²+1/x²=",
     "options": {"A": "7", "B": "9", "C": "11", "D": "5"},
     "answer": "A", "explanation": "(x+1/x)²-2=9-2=7。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "设 m、n 是 x²-2x-4=0 的两根，则 m²+n²=",
     "options": {"A": "12", "B": "4", "C": "8", "D": "16"},
     "answer": "A", "explanation": "(m+n)²-2mn=4+8=12。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "方程 x²-4x+k=0 的一个根比另一个根大 2，则 k=",
     "options": {"A": "3", "B": "4", "C": "5", "D": "2"},
     "answer": "A", "explanation": "和为 4、差为 2 → 根为 1、3，积 k=3。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "用换元法解 (x²+x)²+(x²+x)-6=0，令 y=x²+x，则 y=",
     "options": {"A": "y=2 或 y=-3", "B": "y=3 或 y=-2", "C": "y=6", "D": "y=-6"},
     "answer": "A", "explanation": "y²+y-6=0 → (y+3)(y-2)=0。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "同上题，原方程的实数根是",
     "options": {"A": "x=1 或 x=-2", "B": "x=2 或 x=-3", "C": "x=1 或 x=2", "D": "无实数根"},
     "answer": "A", "explanation": "y=-3 时 x²+x+3=0 的 Δ<0 舍去；y=2 时 x²+x-2=0。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "方程 x²-(a+1)x+a=0（a 为常数）的根是",
     "options": {"A": "x=1 或 x=a", "B": "x=-1 或 x=-a", "C": "x=0 或 x=a", "D": "x=a"},
     "answer": "A", "explanation": "(x-1)(x-a)=0，对任意 a 成立。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "已知 x=1 是方程 x²+bx-2=0 的根，则 b 与另一个根分别是",
     "options": {"A": "b=1，另一根 -2", "B": "b=-1，另一根 2", "C": "b=2，另一根 -1", "D": "b=1，另一根 2"},  # noqa: E501
     "answer": "A", "explanation": "代入得 b=1；积为 -2 → 另一根 -2。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "mc",
     "stem": "若 x₁、x₂ 是 x²-5x+k=0 的两根且 x₁-x₂=1，则 k=",
     "options": {"A": "6", "B": "5", "C": "4", "D": "7"},
     "answer": "A", "explanation": "和 5、差 1 → 根为 3、2 → k=6。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "apply", "kind": "mc",
     "stem": "已知 x+y=5，xy=6，则以 x、y 为根的一元二次方程是",
     "options": {"A": "t²-5t+6=0", "B": "t²+5t+6=0", "C": "t²-6t+5=0", "D": "t²-5t-6=0"},
     "answer": "A", "explanation": "t²-(和)t+(积)=0。"},
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "open",
     "stem": "已知关于 x 的方程 x²-2(k-1)x+k²=0 有两个实数根 x₁、x₂，且 x₁+x₂=1-x₁x₂，求 k 的值。",
     "options": None,
     "answer": "k=-3",
     "explanation": "骨架：和 2(k-1)、积 k²；代入条件得 k²+2k-3=0 → k=1 或 -3；验 Δ=-8k+4≥0 要求 k≤1/2，故 k=1 舍去。"},  # noqa: E501
    {"l4": "ALG-QUAD-L4-mixed", "competency": "analyze", "kind": "open",
     "stem": "定义新运算：a※b=a²-ab。若 x※2=3，求 x 的值。",
     "options": None,
     "answer": "x=3 或 x=-1",
     "explanation": "骨架：按定义 x²-2x=3 → x²-2x-3=0 → (x-3)(x+1)=0。"},
]


def render_draft_text(item: DraftItem) -> str:
    """Render a draft to the paste text shape consumed by the pipeline parser."""
    lines = [item["stem"]]
    if item["kind"] == "mc" and item["options"]:
        for key in ("A", "B", "C", "D"):
            lines.append(f"{key}. {item['options'][key]}")
    lines.append(f"答案: {item['answer']}")
    if item.get("explanation"):
        lines.append(f"解析: {item['explanation']}")
    return "\n".join(lines)


def _draft_fingerprint(item: DraftItem) -> str:
    """Fingerprint exactly as the pipeline computes it (normalize→fingerprint)."""
    from ailos_domain.content.fingerprint import stem_fingerprint
    from ailos_domain.content.pipeline import _normalize_latexish, _parse_simple

    stem, _spec, _answer, _explain = _parse_simple(render_draft_text(item))
    return stem_fingerprint(_normalize_latexish(stem))


def publish_alg_quad_draft_bank(
    pipeline: ContentPipeline,  # noqa: F821
    *,
    skip_fingerprints: frozenset[str] = frozenset(),
    reviewer: str = "owner-approved:2026-08-17",
) -> dict[str, int]:
    """Owner-approved publication of the draft bank through the full pipeline.

    人工发布动作（owner 2026-08-17 裁决「直接发」）：每条草案仍走完整九步流水线
    + QA 门（run_to_publish），不是绕过评审的直写。幂等：已发布指纹
    （PG 投影 skip_fingerprints 或本 store 内）跳过，不重复产生事件。
    """
    from ailos_domain.content.models import SourceLayer
    from ailos_domain.content.pipeline import TaggingInput
    from ailos_domain.subjects import Subject

    stats = {"published": 0, "skipped_existing": 0}
    for draft in ALG_QUAD_DRAFT_ITEMS:
        fp = _draft_fingerprint(draft)
        if fp in skip_fingerprints:
            stats["skipped_existing"] += 1
            continue
        if pipeline.store.published_fingerprint_owner(fp) is not None:
            stats["skipped_existing"] += 1
            continue
        item = pipeline.ingest_text(
            text=render_draft_text(draft),
            source_layer=SourceLayer.AI,
            subject=Subject.MATHEMATICS.value,
            source_url="draft://alg_quad_draft_bank",
        )
        published, question = pipeline.run_to_publish(
            item.id,
            TaggingInput(
                l2_id=ALG_QUAD_L2_ID,
                l4_id=draft["l4"],
                incomplete_tag=False,
                competency=draft["competency"],
                skill_ids=(f"bloom-{draft['competency']}",),
            ),
            reviewer=reviewer,
        )
        if question is None:
            raise RuntimeError(
                f"draft failed pipeline publish: {draft['stem']!r} "
                f"status={published.pipeline_status.value}"
            )
        stats["published"] += 1
    return stats
