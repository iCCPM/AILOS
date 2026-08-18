"""ALG chain draft banks — RAT/EXP/MUL/FAC/EQ1/FRAC，AI 草案待 owner 评审发布。

Authority / process:
- CONTENT_STRATEGY §6 最小内容包：每节点 ≥10 客观题 + ≥2 解答骨架。
- DOMAIN_MODEL §2.4「修改：内容治理；AI 仅草案」——本模块是草案载体，
  **不自动入库、不可被 ItemSelector 选中**；评审通过后逐条走
  ContentPipeline.run_to_publish（九步流水线 + QA 门）才发布。
- 覆盖 6 个 L2、33 个 L4 ×（10 客观 + 2 解答骨架）= 396 条。

字段：l4、competency、kind（mc/open）、stem、options、answer、explanation。
渲染为 Paste 文本格式（与 pipeline._parse_simple 对齐）供流水线消费。
"""

from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ailos_domain.content.pipeline import ContentPipeline

DraftItem = dict[str, Any]

L4_TO_L2: dict[str, str] = {
    "ALG-RAT-L4-concept": "ALG-RAT",
    "ALG-RAT-L4-number-line": "ALG-RAT",
    "ALG-RAT-L4-add-sub": "ALG-RAT",
    "ALG-RAT-L4-mul-div": "ALG-RAT",
    "ALG-RAT-L4-mixed-ops": "ALG-RAT",
    "ALG-RAT-L4-law": "ALG-RAT",
    "ALG-EXP-L4-expression": "ALG-EXP",
    "ALG-EXP-L4-value": "ALG-EXP",
    "ALG-EXP-L4-concept": "ALG-EXP",
    "ALG-EXP-L4-like-terms": "ALG-EXP",
    "ALG-EXP-L4-bracket": "ALG-EXP",
    "ALG-EXP-L4-add-sub": "ALG-EXP",
    "ALG-MUL-L4-power-rules": "ALG-MUL",
    "ALG-MUL-L4-mul": "ALG-MUL",
    "ALG-MUL-L4-div": "ALG-MUL",
    "ALG-MUL-L4-square": "ALG-MUL",
    "ALG-MUL-L4-formula-use": "ALG-MUL",
    "ALG-FAC-L4-common-factor": "ALG-FAC",
    "ALG-FAC-L4-formula": "ALG-FAC",
    "ALG-FAC-L4-cross": "ALG-FAC",
    "ALG-FAC-L4-group": "ALG-FAC",
    "ALG-FAC-L4-mixed": "ALG-FAC",
    "ALG-EQ1-L4-concept": "ALG-EQ1",
    "ALG-EQ1-L4-basic": "ALG-EQ1",
    "ALG-EQ1-L4-bracket-frac": "ALG-EQ1",
    "ALG-EQ1-L4-word-quantity": "ALG-EQ1",
    "ALG-EQ1-L4-word-trip": "ALG-EQ1",
    "ALG-FRAC-L4-concept": "ALG-FRAC",
    "ALG-FRAC-L4-simplify": "ALG-FRAC",
    "ALG-FRAC-L4-mul-div": "ALG-FRAC",
    "ALG-FRAC-L4-add-sub": "ALG-FRAC",
    "ALG-FRAC-L4-solve": "ALG-FRAC",
    "ALG-FRAC-L4-word": "ALG-FRAC",
}

_COMP = ("recall", "understand", "apply", "analyze")
_LETTERS = ("A", "B", "C", "D")


def _fmt(n: int | Fraction) -> str:
    if isinstance(n, Fraction):
        n = n.limit_denominator()
        if n.denominator == 1:
            return str(n.numerator)
        return f"{n.numerator}/{n.denominator}"
    return str(n)


def _paren(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _place(correct: str, distractors: list[str], i: int) -> tuple[dict[str, str], str]:
    """Place correct answer at letter rotating by i; require 3 distinct distractors."""
    seen: list[str] = []
    for d in distractors:
        if d != correct and d not in seen:
            seen.append(d)
        if len(seen) >= 3:
            break
    if len(seen) < 3:
        raise ValueError(
            f"need 3 distinct distractors for {correct!r}; got {seen!r} from {distractors!r}"
        )
    ans = _LETTERS[i % 4]
    opts: dict[str, str] = {}
    di = 0
    for L in _LETTERS:
        if L == ans:
            opts[L] = correct
        else:
            opts[L] = seen[di]
            di += 1
    return opts, ans


def _mc(
    l4: str,
    i: int,
    stem: str,
    correct: str,
    distractors: list[str],
    explanation: str,
    competency: str | None = None,
) -> DraftItem:
    opts, ans = _place(correct, distractors, i)
    return {
        "l4": l4,
        "competency": competency or _COMP[i % 4],
        "kind": "mc",
        "stem": stem,
        "options": opts,
        "answer": ans,
        "explanation": explanation,
    }


def _open(
    l4: str,
    stem: str,
    answer: str,
    explanation: str,
    competency: str = "apply",
) -> DraftItem:
    return {
        "l4": l4,
        "competency": competency,
        "kind": "open",
        "stem": stem,
        "options": None,
        "answer": answer,
        "explanation": explanation,
    }


# ---------------------------------------------------------------------------
# ALG-RAT
# ---------------------------------------------------------------------------


def _gen_rat_concept() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-concept"
    items: list[DraftItem] = []
    for i in range(10):
        a = 2 + i
        b = -(3 + i)
        if i % 5 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列数中，属于整数的是（组号 {i + 1}）",
                    str(a),
                    [
                        f"{a}/{a + 1}",
                        f"√{a + 1}" if a + 1 not in (4, 9, 16, 25) else f"√{a + 2}",
                        "π",
                    ],
                    "整数含正整数、0、负整数；真分数与无理数不是整数。",
                )
            )
        elif i % 5 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列说法正确的是（考察 {i + 1}）",
                    "有理数包括整数和分数",
                    [
                        "有理数就是正数",
                        "负数都不是有理数",
                        "无理数属于有理数",
                    ],
                    "有理数 = 整数 ∪ 分数（含有限/循环小数）。",
                    "understand",
                )
            )
        elif i % 5 == 2:
            items.append(
                _mc(
                    l4,
                    i,
                    f"数 {_paren(b)} 的相反数是",
                    str(-b),
                    [str(b), str(abs(b) + 1), f"1/{abs(b)}"],
                    f"相反数互为相反符号；-({b})={-b}。",
                )
            )
        elif i % 5 == 3:
            items.append(
                _mc(
                    l4,
                    i,
                    f"{a}/{a + 2} 化成小数后是",
                    "有限小数或循环小数，属于有理数",
                    [
                        "无限不循环小数，属于无理数",
                        "不是实数",
                        "只能是整数",
                    ],
                    "分数必为有限或循环小数，故为有理数。",
                    "understand",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列各组中，互为相反数的是（第 {i + 1} 组）",
                    f"{_paren(b)} 与 { -b }",
                    [f"{a} 与 {a}", f"{a} 与 {a + 1}", f"0 与 {a}"],
                    "互为相反数：和为 0。",
                )
            )
    items.append(
        _open(
            l4,
            "写出三个不同的有理数，并说明它们属于整数还是分数。",
            "例如 -2（整数）、0（整数）、3/4（分数）",
            "骨架：有理数=整数或分数；各举一例并归类。",
            "analyze",
        )
    )
    items.append(
        _open(
            l4,
            "判断：所有循环小数都是有理数。说明理由。",
            "正确；循环小数可化为分数，故为有理数",
            "骨架：循环小数 ↔ 分数 ↔ 有理数。",
            "analyze",
        )
    )
    return items


def _gen_rat_number_line() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-number-line"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = -(i + 1)
        if i % 4 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"|{_paren(b)}| 的值是",
                    str(abs(b)),
                    [str(b), str(-abs(b) - 1), "0"],
                    "绝对值非负；负数的绝对值等于其相反数。",
                )
            )
        elif i % 4 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"在数轴上，表示 {_paren(b)} 的点在原点的",
                    "左侧",
                    ["右侧", "与原点重合", "无法确定"],
                    "负数在原点左侧。",
                    "understand",
                )
            )
        elif i % 4 == 2:
            items.append(
                _mc(
                    l4,
                    i,
                    f"数轴上与原点距离为 {a} 的点表示的数是",
                    f"{a} 或 {_paren(-a)}",
                    [str(a), str(-a), f"只有 {a}"],
                    "到原点距离为 a 的点有两个：±a。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"|x|={a}，则 x=",
                    f"{a} 或 {_paren(-a)}",
                    [str(a), f"{a} 或 {a + 1}", "无解"],
                    f"绝对值方程 |x|={a}（a>0）得 x=±{a}。",
                )
            )
    items.append(
        _open(
            l4,
            "在数轴上表示 -3、-1、0、2，并比较它们的大小。",
            "-3<-1<0<2",
            "骨架：左小右大；按位置写出不等式链。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "已知 |x-1|=3，求 x，并结合数轴说明含义。",
            "x=4 或 x=-2",
            "骨架：到 1 的距离为 3；x=1±3。",
            "analyze",
        )
    )
    return items


def _gen_rat_add_sub() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-add-sub"
    items: list[DraftItem] = []
    for i in range(10):
        a = -(i + 2)
        b = i + 3
        c = -(i + 1)
        if i % 3 == 0:
            ans = a + b
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(a)}+{_paren(b)}",
                    _fmt(ans),
                    [_fmt(a - b), _fmt(abs(a) + b), _fmt(a + b + 1)],
                    f"异号相加：取绝对值较大者的符号，绝对值之差。得 {ans}。",
                )
            )
        elif i % 3 == 1:
            ans = a - b
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(a)}-{_paren(b)}",
                    _fmt(ans),
                    [_fmt(a + b), _fmt(b - a), _fmt(a + b + 1)],
                    f"减去一个数等于加上它的相反数：{a}+({-b})={ans}。",
                )
            )
        else:
            ans = a + b + c
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(a)}+{_paren(b)}+{_paren(c)}",
                    _fmt(ans),
                    [_fmt(a + b - c), _fmt(a - b + c), _fmt(-(a + b + c))],
                    f"依次加减：{a}+{b}={a + b}，再加 {c} 得 {ans}。",
                )
            )
    a, b = -7, 12
    items.append(
        _open(
            l4,
            f"计算 {_paren(a)}-{_paren(-b)}+{_paren(-3)}，写出运算步骤。",
            _fmt(a - (-b) + (-3)),
            "骨架：减去负数变为加；再与 -3 合并。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "用加减运算说明：减去一个正数等于加上它的相反数。举一例验算。",
            "例如 5-3=5+(-3)=2",
            "骨架：叙述法则 + 数值验算。",
            "analyze",
        )
    )
    return items


def _gen_rat_mul_div() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-mul-div"
    items: list[DraftItem] = []
    for i in range(10):
        a = -(i + 2)
        b = i + 3
        if i % 4 == 0:
            ans = a * b
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(a)}×{_paren(b)}",
                    _fmt(ans),
                    [_fmt(-ans), _fmt(a + b), _fmt(a - b)],
                    "异号得负；绝对值相乘。",
                )
            )
        elif i % 4 == 1:
            ans = a * a  # positive
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(a)}²",
                    _fmt(ans),
                    [_fmt(a), _fmt(-ans), _fmt(2 * a)],
                    "负数的平方为正。",
                )
            )
        elif i % 4 == 2:
            k = i + 2
            dividend = a * k
            ans = dividend // a
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(dividend)}÷{_paren(a)}",
                    _fmt(ans),
                    [_fmt(-ans), _fmt(dividend + a), _fmt(k + 1)],
                    "同号得正（若积为负÷负）；商为因数。",
                )
            )
        else:
            base = -2
            exp = 1 if (i // 4) % 2 == 0 else 3  # odd powers → negative result
            ans = base**exp
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(base)}^{exp}（题号 {i + 1}）",
                    _fmt(ans),
                    [_fmt(-ans), _fmt(base + exp), _fmt(abs(base) + exp)],
                    "负底数奇次幂为负、偶次幂为正。",
                )
            )
    items.append(
        _open(
            l4,
            "计算 (-3)×4÷(-2)，并说明符号法则。",
            "6",
            "骨架：先乘得 -12，再除以 -2 得 6；异号负、同号正。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "比较 (-2)^4 与 -2^4 是否相等，说明理由。",
            "不相等；(-2)^4=16，而 -2^4=-(2^4)=-16",
            "骨架：强调乘方与负号的结合顺序；偶次幂最能体现差别。",
            "analyze",
        )
    )
    return items


def _gen_rat_mixed_ops() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-mixed-ops"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = -(i + 1)
        c = i + 3
        # a + b * c
        ans = a + b * c
        items.append(
            _mc(
                l4,
                i,
                f"计算 {a}+{_paren(b)}×{c}",
                _fmt(ans),
                [_fmt((a + b) * c), _fmt(a - b * c), _fmt(a * b + c)],
                "先乘除后加减。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 12÷(-3)+(-2)×5，写出运算顺序。",
            "-14",
            "骨架：先 12÷(-3)=-4，(-2)×5=-10；再 -4+(-10)=-14。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "计算 [(-6)+2]×(-3)-4²，并指出中括号与乘方的优先顺序。",
            "(-4)×(-3)-16=12-16=-4",
            "骨架：括号内 → 乘方 → 乘除 → 加减。",
            "analyze",
        )
    )
    return items


def _gen_rat_law() -> list[DraftItem]:
    l4 = "ALG-RAT-L4-law"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 3
        b = i + 5
        c = i + 2
        if i % 3 == 0:
            # distributive: a*(b+c)
            ans = a * (b + c)
            items.append(
                _mc(
                    l4,
                    i,
                    f"用分配律计算 {a}×({b}+{c})",
                    _fmt(ans),
                    [_fmt(a * b + c), _fmt(a + b + c), _fmt(a * b * c)],
                    f"{a}×{b}+{a}×{c}={ans}。",
                )
            )
        elif i % 3 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 {_paren(-a)}+{_paren(b)}+{_paren(a)}，选用合适运算律得",
                    _fmt(b),
                    [_fmt(-b), _fmt(a + b), "0"],
                    "加法交换结合：(-a)+a+b=b。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列计算用了乘法分配律的是（第 {i + 1} 题）",
                    f"{a}×{b}+{a}×{c}={a}({b}+{c})",
                    [
                        f"{a}+{b}={b}+{a}",
                        f"({a}+{b})+{c}={a}+({b}+{c})",
                        f"{a}×{b}={b}×{a}",
                    ],
                    "分配律把乘分配到加的两项。",
                    "understand",
                )
            )
    items.append(
        _open(
            l4,
            "用运算律巧算：99×37+37，写出步骤。",
            "37×(99+1)=37×100=3700",
            "骨架：提公因式 37（分配律逆用）。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "用运算律计算 (-25)×73+(-25)×27，说明用了哪条运算律。",
            "-2500；乘法分配律",
            "骨架：(-25)×(73+27)=(-25)×100=-2500。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# ALG-EXP
# ---------------------------------------------------------------------------


def _gen_exp_expression() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-expression"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 3
        if i % 4 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"用代数式表示：比 a 大 {a} 的数",
                    f"a+{a}",
                    [f"a-{a}", f"{a}a", f"a^{a}"],
                    "大即加。",
                )
            )
        elif i % 4 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"用代数式表示：x 的 {b} 倍与 {a} 的差",
                    f"{b}x-{a}",
                    [f"{b}x+{a}", f"x/{b}-{a}", f"{b}(x-{a})"],
                    "倍即乘，差即减。",
                )
            )
        elif i % 4 == 2:
            items.append(
                _mc(
                    l4,
                    i,
                    f"长方形长 {a}a、宽 b，面积的代数式是",
                    f"{a}ab",
                    [f"{a}a+b", f"2({a}a+b)", f"{a}a/b"],
                    "面积=长×宽。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"一个数的平方与 {a} 的和，设这个数为 x，代数式为",
                    f"x²+{a}",
                    [f"x+{a}", f"(x+{a})²", f"2x+{a}"],
                    "平方再加。",
                )
            )
    items.append(
        _open(
            l4,
            "设某数为 x，用代数式表示：它的 3 倍与 5 的和的一半。",
            "(3x+5)/2",
            "骨架：先 3x+5，再除以 2（或乘 1/2）。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "用代数式表示：n 个同学每人捐 a 元，共捐多少元？若已捐 100 元，还差多少？",
            "共 na 元；还差 (na-100) 元",
            "骨架：总量=人数×每人；差额=总量-已捐。",
            "analyze",
        )
    )
    return items


def _gen_exp_value() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-value"
    items: list[DraftItem] = []
    for i in range(10):
        x = i + 1
        a = i + 2
        # 2x + a
        ans = 2 * x + a
        items.append(
            _mc(
                l4,
                i,
                f"当 x={x} 时，代数式 2x+{a} 的值是",
                _fmt(ans),
                [_fmt(2 * x - a), _fmt(x + a), _fmt(2 * (x + a))],
                f"代入：2×{x}+{a}={ans}。",
            )
        )
    items.append(
        _open(
            l4,
            "当 a=-2，b=3 时，求 2a²-ab+b 的值。",
            "2*4-(-2)*3+3=8+6+3=17",
            "骨架：先算幂，再代入乘除加减。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "已知 x=3 时代数式 kx-5 的值为 4，求 k。",
            "k=3",
            "骨架：3k-5=4 → 3k=9 → k=3。",
            "analyze",
        )
    )
    return items


def _gen_exp_concept() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-concept"
    items: list[DraftItem] = []
    for i in range(10):
        n = i + 2
        if i % 3 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"单项式 3x^{n}y 的次数是",
                    str(n + 1),
                    [str(n), str(n + 2), str(3 * n)],
                    "单项式次数=各字母指数之和。",
                )
            )
        elif i % 3 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"多项式 2x²+{n}x-1 是几次几项式",
                    "二次三项式",
                    ["一次三项式", "二次二项式", "三次三项式"],
                    "最高次为 2，共三项。",
                    "understand",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列式子中，是整式中多项式的是（组 {i + 1}）",
                    f"x²+{n}x+1",
                    [f"1/x+{n}", f"√x+{n}", f"{n}/x"],
                    "多项式是若干单项式的和；含分母字母或根号通常不是整式多项式。",
                )
            )
    items.append(
        _open(
            l4,
            "指出 4xy² 的系数、次数，以及它含有的字母。",
            "系数 4，次数 3，字母 x、y",
            "骨架：系数=数字因数；次数=指数和。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "说明单项式与多项式的区别，并各举一例。",
            "单项式是整式中的一项，如 3x²；多项式是多项之和，如 x²+1",
            "骨架：定义对比 + 例子。",
            "analyze",
        )
    )
    return items


def _gen_exp_like_terms() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-like-terms"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 5
        ans = a + b
        items.append(
            _mc(
                l4,
                i,
                f"合并同类项：{a}x²+{b}x²=",
                f"{ans}x²",
                [f"{ans}x", f"{a * b}x²", f"{ans}x⁴"],
                "同类项系数相加，字母与指数不变。",
            )
        )
    items.append(
        _open(
            l4,
            "合并同类项：3a²b-5a²b+2ab²-ab²。",
            "-2a²b+ab²",
            "骨架：a²b 同类合并；ab² 同类合并。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "判断 2x²y 与 -5yx² 是否同类项，并说明理由。",
            "是；所含字母相同且相同字母的指数分别相等",
            "骨架：同类项定义（与系数、字母顺序无关）。",
            "analyze",
        )
    )
    return items


def _gen_exp_bracket() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-bracket"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 3
        if i % 2 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"去括号：{a}+(x-{b})",
                    f"{a}+x-{b}",
                    [f"{a}+x+{b}", f"{a}-x+{b}", f"{a}-x-{b}"],
                    "括号前是正号，去括号不变号。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"去括号：{a}-(x-{b})",
                    f"{a}-x+{b}",
                    [f"{a}-x-{b}", f"{a}+x-{b}", f"{a}+x+{b}"],
                    "括号前是负号，去括号各项变号。",
                )
            )
    items.append(
        _open(
            l4,
            "去括号并合并：5x-(2x-3)+(-x+1)。",
            "2x+4",
            "骨架：5x-2x+3-x+1=2x+4。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "把 2a-3b+c 添括号，使括号内含后两项且括号前为减号。",
            "2a-(3b-c)",
            "骨架：添减号括号要变号：-(3b-c)=-3b+c。",
            "analyze",
        )
    )
    return items


def _gen_exp_add_sub() -> list[DraftItem]:
    l4 = "ALG-EXP-L4-add-sub"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 1
        b = i + 2
        c = i + 3
        # (ax+b) + (cx - 1) = (a+c)x + (b-1)
        ans_coef = a + c
        ans_const = b - 1
        if ans_const == 0:
            correct = f"{ans_coef}x"
        elif ans_const > 0:
            correct = f"{ans_coef}x+{ans_const}"
        else:
            correct = f"{ans_coef}x{ans_const}"
        items.append(
            _mc(
                l4,
                i,
                f"计算 ({a}x+{b})+({c}x-1)",
                correct,
                [
                    f"{a + c}x+{b + 1}",
                    f"{a - c}x+{b - 1}",
                    f"{a * c}x+{b - 1}",
                ],
                "同类项合并：一次项与常数项分别相加。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 (3x²-2x+1)-(x²+4x-5)。",
            "2x²-6x+6",
            "骨架：去括号变号后合并同类项。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "先化简再求值：2(a-1)-(a-3)，其中 a=5。",
            "化简得 a+1；当 a=5 时值为 6",
            "骨架：2a-2-a+3=a+1；代入得 6。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# ALG-MUL
# ---------------------------------------------------------------------------


def _gen_mul_power_rules() -> list[DraftItem]:
    l4 = "ALG-MUL-L4-power-rules"
    items: list[DraftItem] = []
    for i in range(10):
        m = i + 2
        n = i + 3
        if i % 3 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 a^{m}·a^{n}=",
                    f"a^{m + n}",
                    [f"a^{m * n}", f"a^{m - n}", f"2a^{m + n}"],
                    "同底数幂相乘，底数不变指数相加。",
                )
            )
        elif i % 3 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 (a^{m})^{n}=",
                    f"a^{m * n}",
                    [f"a^{m + n}", f"a^{m - n}", f"na^{m}"],
                    "幂的乘方，底数不变指数相乘。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"计算 (ab)^{m}=",
                    f"a^{m}b^{m}",
                    [f"a^{m}b", f"ab^{m}", f"a^{m}+b^{m}"],
                    "积的乘方等于各因数乘方的积。",
                )
            )
    items.append(
        _open(
            l4,
            "化简：a^5·a^2÷a^3。",
            "a^4",
            "骨架：a^{5+2-3}=a^4。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "用幂的运算性质说明为什么 (a^2)^3=a^6，而不是 a^5。",
            "幂的乘方指数相乘：2×3=6",
            "骨架：对比“相乘加指数 / 乘方乘指数”。",
            "analyze",
        )
    )
    return items


def _gen_mul_mul() -> list[DraftItem]:
    l4 = "ALG-MUL-L4-mul"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 3
        # a x * (x + b) = a x^2 + a b x
        items.append(
            _mc(
                l4,
                i,
                f"计算 {a}x(x+{b})",
                f"{a}x²+{a * b}x",
                [f"{a}x²+{b}", f"{a}x+{b}", f"{a}x²+{b}x"],
                "单项式乘多项式：分配到每一项。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 (x+2)(x+5)。",
            "x²+7x+10",
            "骨架：多项式相乘，逐项分配后合并。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "计算 (2x-1)(x+3)，并指出二次项系数。",
            "2x²+5x-3；二次项系数 2",
            "骨架：展开合并；看 x² 系数。",
            "analyze",
        )
    )
    return items


def _gen_mul_div() -> list[DraftItem]:
    l4 = "ALG-MUL-L4-div"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 3
        # (a x^2 + a b x) / (a x) = x + b
        items.append(
            _mc(
                l4,
                i,
                f"计算 ({a}x²+{a * b}x)÷({a}x)",
                f"x+{b}",
                [f"x-{b}", f"{a}x+{b}", f"x²+{b}"],
                "多项式除以单项式：逐项除后相加。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 (6x³-9x²)÷(3x)。",
            "2x²-3x",
            "骨架：6x³/(3x)=2x²，-9x²/(3x)=-3x。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "说明整式除法中为什么除式不能为 0，并举一例。",
            "除数为 0 无意义；如 (2x)÷0 无意义",
            "骨架：除法定义要求除数非零。",
            "analyze",
        )
    )
    return items


def _gen_mul_square() -> list[DraftItem]:
    l4 = "ALG-MUL-L4-square"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 1
        if i % 2 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"展开 (x+{a})(x-{a})",
                    f"x²-{a * a}",
                    [f"x²+{a * a}", f"x²+{2 * a}x+{a * a}", f"x²-{2 * a}x+{a * a}"],
                    "平方差公式：(x+a)(x-a)=x²-a²。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"展开 (x+{b})²",
                    f"x²+{2 * b}x+{b * b}",
                    [f"x²+{b * b}", f"x²-{2 * b}x+{b * b}", f"x²+{b}x+{b}"],
                    "完全平方公式：(x+b)²=x²+2bx+b²。",
                )
            )
    items.append(
        _open(
            l4,
            "用平方差公式计算 102×98。",
            "9996",
            "骨架：(100+2)(100-2)=100²-2²=10000-4。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "展开 (2x-3)²，并指出一次项系数。",
            "4x²-12x+9；一次项系数 -12",
            "骨架：(2x)²-2·2x·3+3²。",
            "analyze",
        )
    )
    return items


def _gen_mul_formula_use() -> list[DraftItem]:
    l4 = "ALG-MUL-L4-formula-use"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 3
        # (a+1)^2 - (a-1)^2 = 4a
        ans = 4 * a
        items.append(
            _mc(
                l4,
                i,
                f"已知计算式 ({a}+1)²-({a}-1)²，其值是",
                _fmt(ans),
                [_fmt(2 * a), _fmt(a + 1), _fmt(4 * a + 2)],
                "平方差或展开：差为 4a。",
            )
        )
    items.append(
        _open(
            l4,
            "已知 x+y=5，xy=3，求 x²+y²。",
            "19",
            "骨架：x²+y²=(x+y)²-2xy=25-6=19。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "用乘法公式化简 (x+2)²-(x+2)(x-2)，再求 x=3 时的值。",
            "化简得 4x+8；x=3 时值为 20",
            "骨架：提 (x+2)： (x+2)[(x+2)-(x-2)]=(x+2)·4=4x+8。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# ALG-FAC
# ---------------------------------------------------------------------------


def _gen_fac_common_factor() -> list[DraftItem]:
    l4 = "ALG-FAC-L4-common-factor"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        items.append(
            _mc(
                l4,
                i,
                f"提公因式：{a}x²+{2 * a}x=",
                f"{a}x(x+2)",
                [f"{a}(x²+2x)", f"x({a}x+{2 * a})", f"{a}x(x+{2 * a})"],
                f"公因式为 {a}x。",
            )
        )
    items.append(
        _open(
            l4,
            "提公因式分解：6x³y-9x²y²。",
            "3x²y(2x-3y)",
            "骨架：公因式 3x²y。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "分解因式 3(a-b)-x(a-b)，并说明提的是什么公因式。",
            "(a-b)(3-x)；公因式是 (a-b)",
            "骨架：整体当作因式提取。",
            "analyze",
        )
    )
    return items


def _gen_fac_formula() -> list[DraftItem]:
    l4 = "ALG-FAC-L4-formula"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        if i % 2 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"分解因式：x²-{a * a}",
                    f"(x+{a})(x-{a})",
                    [f"(x+{a})²", f"(x-{a})²", f"x(x-{a * a})"],
                    "平方差公式。",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"分解因式：x²+{2 * a}x+{a * a}",
                    f"(x+{a})²",
                    [f"(x-{a})²", f"(x+{a})(x-{a})", f"x(x+{2 * a})"],
                    "完全平方公式。",
                )
            )
    items.append(
        _open(
            l4,
            "分解因式：4x²-12x+9。",
            "(2x-3)²",
            "骨架：识别完全平方。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "分解因式 a⁴-b⁴（可分步用平方差）。",
            "(a²+b²)(a+b)(a-b)",
            "骨架：先 a⁴-b⁴=(a²+b²)(a²-b²)，再分解 a²-b²。",
            "analyze",
        )
    )
    return items


def _gen_fac_cross() -> list[DraftItem]:
    l4 = "ALG-FAC-L4-cross"
    items: list[DraftItem] = []
    for i in range(10):
        p = i + 2
        q = i + 3
        # (x+p)(x+q) = x²+(p+q)x+pq
        s = p + q
        prod = p * q
        items.append(
            _mc(
                l4,
                i,
                f"用十字相乘法分解：x²+{s}x+{prod}",
                f"(x+{p})(x+{q})",
                [f"(x-{p})(x-{q})", f"(x+{p})(x-{q})", f"(x+{prod})(x+1)"],
                f"两数之和 {s}、之积 {prod}。",
            )
        )
    items.append(
        _open(
            l4,
            "用十字相乘法分解多项式 x²减去5x再加上6。",
            "(x-2)(x-3)",
            "骨架：-2+-3=-5，(-2)×(-3)=6。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "分解 2x²+5x-3，写出十字相乘的思考过程。",
            "(2x-1)(x+3)",
            "骨架：找两数使交叉项之和为 5x、常数积为 -3。",
            "analyze",
        )
    )
    return items


def _gen_fac_group() -> list[DraftItem]:
    l4 = "ALG-FAC-L4-group"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # x² + a x + x + a = (x+a)(x+1) wait: x(x+a)+1(x+a)=(x+1)(x+a)
        items.append(
            _mc(
                l4,
                i,
                f"分组分解：x²+{a}x+x+{a}",
                f"(x+1)(x+{a})",
                [f"(x+{a})²", f"x(x+{a}+1)", f"(x-1)(x+{a})"],
                f"分组：x(x+{a})+1(x+{a})。",
            )
        )
    items.append(
        _open(
            l4,
            "分组分解：ax+ay+bx+by。",
            "(a+b)(x+y)",
            "骨架：a(x+y)+b(x+y)。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "分解 x³+2x²+x+2，说明如何分组。",
            "(x+2)(x²+1)（或等价形式）",
            "骨架：x²(x+2)+1(x+2)=(x²+1)(x+2)。",
            "analyze",
        )
    )
    return items


def _gen_fac_mixed() -> list[DraftItem]:
    l4 = "ALG-FAC-L4-mixed"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # a(x² - 1) = a(x+1)(x-1)
        items.append(
            _mc(
                l4,
                i,
                f"完全分解：{a}x²-{a}",
                f"{a}(x+1)(x-1)",
                [f"{a}(x²-1)", f"(x+{a})(x-{a})", f"{a}x(x-1)"],
                "先提公因式再平方差。",
            )
        )
    items.append(
        _open(
            l4,
            "完全分解因式：2x²-8。",
            "2(x+2)(x-2)",
            "骨架：提 2 得 2(x²-4)，再平方差。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "先因式分解再求值：x²-4 在 x=5 时的值，并与直接代入比较。",
            "(x-2)(x+2)；x=5 时为 21；与 25-4=21 一致",
            "骨架：分解 → 代入；验算。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# ALG-EQ1
# ---------------------------------------------------------------------------


def _gen_eq1_concept() -> list[DraftItem]:
    l4 = "ALG-EQ1-L4-concept"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        if i % 3 == 0:
            items.append(
                _mc(
                    l4,
                    i,
                    f"方程 x-{a}=0 的解是",
                    f"x={a}",
                    [f"x=-{a}", f"x={a + 1}", "无解"],
                    "使方程左右相等的未知数的值叫解。",
                )
            )
        elif i % 3 == 1:
            items.append(
                _mc(
                    l4,
                    i,
                    f"根据等式性质，方程两边同加 {a}，方程的解",
                    "不变",
                    ["一定改变", "可能改变", "无解"],
                    "等式两边同加（减）同一个数，等式仍成立。",
                    "understand",
                )
            )
        else:
            items.append(
                _mc(
                    l4,
                    i,
                    f"下列是一元一次方程的是（第 {i + 1} 题）",
                    f"2x+{a}=0",
                    [f"x²+{a}=0", f"2/x={a}", f"x+y={a}"],
                    "只含一个未知数，且未知数次数是 1 的整式方程。",
                )
            )
    items.append(
        _open(
            l4,
            "什么叫方程的解？检验 x=2 是不是方程 3x-1=5 的解。",
            "使方程成立的未知数值叫解；3×2-1=5，是解",
            "骨架：定义 + 代入检验。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "举例说明：方程两边同乘 0 为什么不能保持同解。",
            "如 x=1，两边乘 0 得 0=0，解集被扩大",
            "骨架：等式性质要求乘数非零（讨论同解变形）。",
            "analyze",
        )
    )
    return items


def _gen_eq1_basic() -> list[DraftItem]:
    l4 = "ALG-EQ1-L4-basic"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 5
        # a x + b = 3a  → x = (3a - b)/a
        rhs = 3 * a
        ans = Fraction(rhs - b, a)
        items.append(
            _mc(
                l4,
                i,
                f"解方程：{a}x+{b}={rhs}",
                f"x={_fmt(ans)}",
                [
                    f"x={_fmt(Fraction(rhs + b, a))}",
                    f"x={_fmt(Fraction(b - rhs, a))}",
                    f"x={a}",
                ],
                f"移项：{a}x={rhs}-{b}；两边除以 {a}。",
            )
        )
    items.append(
        _open(
            l4,
            "解方程：3x-7=2x+5。",
            "x=12",
            "骨架：移项 3x-2x=5+7 → x=12。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "解方程 5x+2=3x-6，并代入检验。",
            "x=-4；检验：左边 -18，右边 -18",
            "骨架：移项合并；代入左右两边。",
            "analyze",
        )
    )
    return items


def _gen_eq1_bracket_frac() -> list[DraftItem]:
    l4 = "ALG-EQ1-L4-bracket-frac"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # 2(x - a) = x + a  → 2x - 2a = x + a → x = 3a
        ans = 3 * a
        items.append(
            _mc(
                l4,
                i,
                f"解方程：2(x-{a})=x+{a}",
                f"x={ans}",
                [f"x={a}", f"x={2 * a}", f"x={-a}"],
                "去括号：2x-2a=x+a → x=3a。",
            )
        )
    items.append(
        _open(
            l4,
            "解方程：3(x-1)-2(x+2)=5。",
            "x=12",
            "骨架：去括号 3x-3-2x-4=5 → x-7=5 → x=12。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "解方程 (x-1)/2+(x+3)/3=2，写出去分母步骤。",
            "x=1",
            "骨架：两边乘 6：3(x-1)+2(x+3)=12 → 5x+3=12 → x=1。",
            "analyze",
        )
    )
    return items


def _gen_eq1_word_quantity() -> list[DraftItem]:
    l4 = "ALG-EQ1-L4-word-quantity"
    items: list[DraftItem] = []
    for i in range(10):
        # 和为 a、差为 b（均取偶数保证整数解）
        a = 2 * (6 + i)
        b = 2 * (1 + (i % 3))
        big = (a + b) // 2
        small = (a - b) // 2
        items.append(
            _mc(
                l4,
                i,
                f"两数之和为 {a}，差为 {b}，较大的数是",
                _fmt(big),
                [_fmt(small), _fmt(a), _fmt(b)],
                f"设较大为 x，则 x+(x-{b})={a} → x={big}。",
            )
        )
    items.append(
        _open(
            l4,
            "甲数比乙数的 2 倍多 3，两数之和为 39，求两数。",
            "甲 27，乙 12",
            "骨架：设乙为 x，甲=2x+3；2x+3+x=39 → x=12。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "买 3 支笔和 2 本本子共 18 元，笔单价比本子贵 1 元，求笔、本单价。",
            "笔 4 元，本 3 元",
            "骨架：设本单价 x，笔 x+1；3(x+1)+2x=18 → x=3。",
            "analyze",
        )
    )
    return items


def _gen_eq1_word_trip() -> list[DraftItem]:
    l4 = "ALG-EQ1-L4-word-trip"
    items: list[DraftItem] = []
    for i in range(10):
        v = 40 + 5 * i
        t = 2 + (i % 3)
        s = v * t
        items.append(
            _mc(
                l4,
                i,
                f"一辆车以 {v} km/h 行驶 {t} 小时，路程是",
                f"{s} km",
                [f"{v + t} km", f"{v - t} km", f"{v // t} km"],
                "路程=速度×时间。",
            )
        )
    items.append(
        _open(
            l4,
            "甲乙两地相距 240 km，汽车速度 60 km/h，求行驶时间。",
            "4 小时",
            "骨架：t=s/v=240/60=4。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "一项工程甲独做 10 天完成，乙独做 15 天完成，两人合作几天完成？列方程求解。",
            "6 天",
            "骨架：设合作 x 天；x/10+x/15=1 → 3x+2x=30 → x=6。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# ALG-FRAC
# ---------------------------------------------------------------------------


def _gen_frac_concept() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-concept"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        items.append(
            _mc(
                l4,
                i,
                f"分式 1/(x-{a}) 有意义，则 x 满足",
                f"x≠{a}",
                [f"x={a}", f"x>{a}", "x≠0"],
                "分母不为 0。",
            )
        )
    items.append(
        _open(
            l4,
            "当 x 为何值时，分式 (x-1)/(x+2) 有意义？",
            "x≠-2",
            "骨架：分母 x+2≠0。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "说明分式基本性质，并用例子验证。",
            "分子分母同乘（或同除）不等于 0 的整式，分式值不变；如 1/2=2/4",
            "骨架：叙述性质 + 数值例。",
            "analyze",
        )
    )
    return items


def _gen_frac_simplify() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-simplify"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # (a x) / (a y) = x/y  but keep polynomial: (2a x)/(a) = 2x when cancel a
        items.append(
            _mc(
                l4,
                i,
                f"约分：({2 * a}x)/({a})",
                "2x",
                [f"{2 * a}x", f"x/{a}", f"{a + 1}x"],
                f"约去公因式 {a}。",
            )
        )
    items.append(
        _open(
            l4,
            "约分：(x²-1)/(x-1)（x≠1）。",
            "x+1",
            "骨架：分子平方差后约去 (x-1)。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "通分：1/x 与 1/(x+1)，写出最简公分母与结果。",
            "公分母 x(x+1)；结果 (x+1)/[x(x+1)] 与 x/[x(x+1)]",
            "骨架：公分母为两分母之积（互质时）。",
            "analyze",
        )
    )
    return items


def _gen_frac_mul_div() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-mul-div"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        b = i + 4  # deliberately ≠ a+1 so a/b ≠ a/(a+1)
        # (a/b) * (b/(a+1)) = a/(a+1)
        correct = f"{a}/{a + 1}"
        items.append(
            _mc(
                l4,
                i,
                f"计算 ({a}/{b})×({b}/{a + 1})",
                correct,
                [f"{a}/{b}", f"{b}/{a + 1}", f"{a * b}/{a + 1}"],
                "约分后相乘。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 (x/y)÷(x²/y)（x≠0，y≠0）。",
            "1/x",
            "骨架：除以一个分式=乘它的倒数；(x/y)·(y/x²)=1/x。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "计算 (a²-1)/(a) × a/(a+1)（a≠0，a≠-1），并说明约分依据。",
            "a-1",
            "骨架：分子平方差约 (a+1)；再约 a。",
            "analyze",
        )
    )
    return items


def _gen_frac_add_sub() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-add-sub"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # 1/a + 1/(a+1) = (2a+1)/(a(a+1))
        num = 2 * a + 1
        correct = f"{num}/[{a}({a + 1})]"
        items.append(
            _mc(
                l4,
                i,
                f"计算 1/{a}+1/{a + 1}",
                correct,
                [
                    f"{2}/{a + a + 1}",
                    f"1/{a * (a + 1)}",
                    f"{num}/{a + a + 1}",
                ],
                f"通分母为 {a}({a + 1})。",
            )
        )
    items.append(
        _open(
            l4,
            "计算 1/(x-1)-1/(x+1)（x≠±1）。",
            "2/[(x-1)(x+1)]",
            "骨架：通分：(x+1)-(x-1)=2。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "计算 x/(x+1)+1/(x+1)，并化简。",
            "1（x≠-1）",
            "骨架：同分母相加得 (x+1)/(x+1)=1。",
            "analyze",
        )
    )
    return items


def _gen_frac_solve() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-solve"
    items: list[DraftItem] = []
    for i in range(10):
        a = i + 2
        # 1/(x-a) = 1/2 → x = a+2 (extraneous check: x≠a)
        ans = a + 2
        items.append(
            _mc(
                l4,
                i,
                f"解分式方程：1/(x-{a})=1/2",
                f"x={ans}",
                [f"x={a}", f"x={a + 1}", f"x={a - 1}"],
                f"去分母得 2=x-{a}；验根 x≠{a}。",
            )
        )
    items.append(
        _open(
            l4,
            "解方程：1/x+1/(x-1)=0，并验根。",
            "x=1/2",
            "骨架：通分 (x-1)+x=0 → 2x=1；x≠0，x≠1，均通过。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "解方程 (x+1)/(x-1)=2，说明为何要验根。",
            "x=3；去分母可能产生使分母为 0 的增根",
            "骨架：x+1=2(x-1) → x=3；x≠1。",
            "analyze",
        )
    )
    return items


def _gen_frac_word() -> list[DraftItem]:
    l4 = "ALG-FRAC-L4-word"
    items: list[DraftItem] = []
    for i in range(10):
        # work: A alone  a days, together finish in t, find B
        a = 6 + i
        t = 3 + (i % 2)
        # 1/a + 1/b = 1/t → 1/b = 1/t - 1/a = (a-t)/(a t) → b = a t /(a-t)
        if a <= t:
            a = t + 2 + i
        b = Fraction(a * t, a - t)
        items.append(
            _mc(
                l4,
                i,
                f"甲独做需 {a} 天完成，甲乙合作需 {t} 天完成，则乙独做需",
                f"{_fmt(b)} 天",
                [f"{a - t} 天", f"{a + t} 天", f"{a + 1} 天"],
                f"1/{a}+1/x=1/{t} → x={_fmt(b)}。",
            )
        )
    items.append(
        _open(
            l4,
            "一水管单独注满水池需 8 小时，另一管需 12 小时，两管同开几小时注满？列分式方程。",
            "24/5 小时（或 4.8 小时）",
            "骨架：x/8+x/12=1 → 3x+2x=24 → x=24/5。",
            "apply",
        )
    )
    items.append(
        _open(
            l4,
            "行程：A、B 两地相距 120 km，快车是慢车 1.5 倍，"
            "慢车晚出发 1 小时仍同时到达，求慢车速度。",
            "慢车 80 km/h（快车 120 km/h）",
            "骨架：设慢车 v，120/v - 120/(1.5v)=1 → 解得 v=80。",
            "analyze",
        )
    )
    return items


# ---------------------------------------------------------------------------
# Assemble
# ---------------------------------------------------------------------------

_GENERATORS = (
    _gen_rat_concept,
    _gen_rat_number_line,
    _gen_rat_add_sub,
    _gen_rat_mul_div,
    _gen_rat_mixed_ops,
    _gen_rat_law,
    _gen_exp_expression,
    _gen_exp_value,
    _gen_exp_concept,
    _gen_exp_like_terms,
    _gen_exp_bracket,
    _gen_exp_add_sub,
    _gen_mul_power_rules,
    _gen_mul_mul,
    _gen_mul_div,
    _gen_mul_square,
    _gen_mul_formula_use,
    _gen_fac_common_factor,
    _gen_fac_formula,
    _gen_fac_cross,
    _gen_fac_group,
    _gen_fac_mixed,
    _gen_eq1_concept,
    _gen_eq1_basic,
    _gen_eq1_bracket_frac,
    _gen_eq1_word_quantity,
    _gen_eq1_word_trip,
    _gen_frac_concept,
    _gen_frac_simplify,
    _gen_frac_mul_div,
    _gen_frac_add_sub,
    _gen_frac_solve,
    _gen_frac_word,
)


def build_alg_chain_draft_items() -> list[DraftItem]:
    items: list[DraftItem] = []
    for gen in _GENERATORS:
        batch = gen()
        if len(batch) != 12:
            raise RuntimeError(f"{gen.__name__} produced {len(batch)} items, expected 12")
        items.extend(batch)
    return items


ALG_CHAIN_DRAFT_ITEMS: list[DraftItem] = build_alg_chain_draft_items()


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


def publish_alg_chain_draft_bank(
    pipeline: ContentPipeline,
    *,
    skip_fingerprints: frozenset[str] = frozenset(),
    reviewer: str = "owner-approved:2026-08-17",
) -> dict[str, int]:
    """Owner-approved publication of the chain draft bank through the full pipeline."""
    from ailos_domain.content.models import SourceLayer
    from ailos_domain.content.pipeline import TaggingInput
    from ailos_domain.subjects import Subject

    stats = {"published": 0, "skipped_existing": 0}
    for draft in ALG_CHAIN_DRAFT_ITEMS:
        fp = _draft_fingerprint(draft)
        if fp in skip_fingerprints:
            stats["skipped_existing"] += 1
            continue
        if pipeline.store.published_fingerprint_owner(fp) is not None:
            stats["skipped_existing"] += 1
            continue
        l2_id = L4_TO_L2[draft["l4"]]
        item = pipeline.ingest_text(
            text=render_draft_text(draft),
            source_layer=SourceLayer.AI,
            subject=Subject.MATHEMATICS.value,
            source_url="draft://alg_chain_draft_bank",
        )
        published, question = pipeline.run_to_publish(
            item.id,
            TaggingInput(
                l2_id=l2_id,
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
