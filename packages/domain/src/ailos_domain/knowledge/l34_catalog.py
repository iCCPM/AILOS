"""sz_junior_math full L3/L4 expansion catalog (owner-approved 2026-08-17).

Authority: docs/SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md §4b（全量 L3/L4 展开表）。
AI 草案 → owner 人工发布（内容治理流程，见 DOMAIN_MODEL §2.4「修改：内容治理；AI 仅草案」）。

Scope notes:
- Covers every non-ZKS L2 (43 topics). ALG-QUAD 数据仍由 fixtures.py 的
  原有常量承载（含 L4 精细 Prerequisite），本目录不重复定义。
- ZKS 中考专题是引用型节点（KG 文档 §2.6「不发明新数学对象」），不展开 L3/L4，
  mastery 维持显式 ``l2_fallback``。

ID 规范（KG 文档 §3）：``{L2}-L3-{slug}`` / ``{L2}-L4-{slug}``。
L4 默认挂在 L3 下（Contains）；``derived`` 条目直接挂 L2（Derived 边，跨课时综合）。
"""

from __future__ import annotations

# (l4_slug, l4_name)
L4Entry = tuple[str, str]
# (l3_slug, l3_name, [l4 entries])
L3Entry = tuple[str, str, list[L4Entry]]
# l2_id -> (lessons, derived_l4_entries)
ExpansionEntry = tuple[list[L3Entry], list[L4Entry]]

L34_EXPANSION: dict[str, ExpansionEntry] = {
    # ---------------- 数与代数（ALG，ALG-QUAD 除外） ----------------
    "ALG-RAT": (
        [
            ("concept", "有理数的概念与数轴", [
                ("concept", "有理数分类与意义"),
                ("number-line", "数轴、相反数与绝对值"),
            ]),
            ("ops", "有理数四则运算", [
                ("add-sub", "加减运算与符号法则"),
                ("mul-div", "乘除与乘方运算"),
            ]),
            ("mixed", "混合运算与运算律", [
                ("mixed-ops", "有理数混合运算"),
                ("law", "运算律简化计算"),
            ]),
        ],
        [],
    ),
    "ALG-EXP": (
        [
            ("letters", "字母表示数与代数式", [
                ("expression", "列代数式"),
                ("value", "代数式求值"),
            ]),
            ("terms", "整式与同类项", [
                ("concept", "单项式、多项式与次数"),
                ("like-terms", "合并同类项"),
            ]),
            ("add-sub", "整式加减与去括号", [
                ("bracket", "去括号与添括号"),
                ("add-sub", "整式加减运算"),
            ]),
        ],
        [],
    ),
    "ALG-MUL": (
        [
            ("power", "幂的运算", [
                ("power-rules", "同底数幂乘除、幂的乘方、积的乘方"),
            ]),
            ("mul-div", "整式乘除", [
                ("mul", "单项式×多项式、多项式×多项式"),
                ("div", "整式除法"),
            ]),
            ("formula", "乘法公式", [
                ("square", "平方差与完全平方公式"),
                ("formula-use", "乘法公式化简与求值"),
            ]),
        ],
        [],
    ),
    "ALG-FAC": (
        [
            ("methods", "提公因式与公式法", [
                ("common-factor", "提公因式法"),
                ("formula", "公式法（平方差/完全平方）"),
            ]),
            ("advanced", "十字相乘与分组分解", [
                ("cross", "十字相乘法"),
                ("group", "分组分解法"),
            ]),
        ],
        [("mixed", "因式分解综合与求值应用")],
    ),
    "ALG-FRAC": (
        [
            ("concept", "分式的意义与性质", [
                ("concept", "分式有意义条件与基本性质"),
                ("simplify", "约分与通分"),
            ]),
            ("ops", "分式运算", [
                ("mul-div", "分式乘除"),
                ("add-sub", "分式加减"),
            ]),
            ("equation", "分式方程", [
                ("solve", "解分式方程与验根"),
                ("word", "分式方程应用题"),
            ]),
        ],
        [],
    ),
    "ALG-REAL": (
        [
            ("roots", "平方根与立方根", [
                ("sqrt", "平方根与算术平方根"),
                ("cbrt", "立方根"),
            ]),
            ("real", "实数与数轴、估算", [
                ("classify", "无理数识别与实数分类"),
                ("estimate", "无理数估算与比较大小"),
                ("ops", "实数运算"),
            ]),
        ],
        [],
    ),
    "ALG-RAD": (
        [
            ("concept", "二次根式意义与性质", [
                ("concept", "有意义条件与 (√a)²、√(a²)"),
                ("simplify", "最简二次根式化简"),
            ]),
            ("ops", "二次根式运算", [
                ("mul-div", "二次根式乘除"),
                ("add-sub", "二次根式加减与混合运算"),
            ]),
        ],
        [],
    ),
    "ALG-EQ1": (
        [
            ("concept", "方程与等式性质", [
                ("concept", "方程、解与等式基本性质"),
            ]),
            ("solve", "解一元一次方程", [
                ("basic", "移项、合并同类项求解"),
                ("bracket-frac", "去括号、去分母求解"),
            ]),
            ("word", "列方程解应用题", [
                ("word-quantity", "和差倍分与配套问题"),
                ("word-trip", "行程与工程问题"),
            ]),
        ],
        [],
    ),
    "ALG-EQ2": (
        [
            ("solve", "代入与加减消元", [
                ("substitution", "代入消元法"),
                ("elimination", "加减消元法"),
            ]),
            ("word", "方程组应用", [
                ("word", "二元应用题（配套、行程、费用）"),
            ]),
            ("link", "方程组与一次函数图象", [
                ("graph-link", "方程组的解与两直线交点"),
            ]),
        ],
        [],
    ),
    "ALG-INEQ": (
        [
            ("concept", "不等式性质与解集", [
                ("property", "不等式基本性质（含变号）"),
                ("number-line", "解集的数轴表示"),
            ]),
            ("solve", "解不等式（组）", [
                ("solve", "一元一次不等式求解"),
                ("system", "不等式组与整数解"),
            ]),
            ("word", "不等式应用", [
                ("word", "方案与最值型应用题"),
            ]),
        ],
        [],
    ),
    "ALG-REASON": (
        [
            ("identity", "恒等变形与求值", [
                ("transform", "条件等式变形求值"),
                ("complete-square", "配方法求最值与非负性"),
            ]),
            ("proof", "代数推理与规律", [
                ("pattern", "数式规律探究与归纳"),
                ("proof", "简单代数恒等式说明"),
            ]),
        ],
        [],
    ),
    # ---------------- 函数（FUN） ----------------
    "FUN-VAR": (
        [
            ("representation", "变量关系的三种表示", [
                ("table", "表格法读变量关系"),
                ("formula-graph", "关系式与图象互读"),
            ]),
            ("change", "变化过程分析", [
                ("graph-read", "图象变化趋势与分段解读"),
            ]),
        ],
        [],
    ),
    "FUN-CON": (
        [
            ("concept", "函数概念", [
                ("concept", "函数定义与自变量取值范围"),
                ("value", "函数值与对应关系"),
            ]),
            ("representation", "函数的表示方法", [
                ("repr", "解析式/列表/图象三种表示转换"),
            ]),
        ],
        [],
    ),
    "FUN-LIN": (
        [
            ("concept", "正比例与一次函数概念", [
                ("concept", "一次函数定义与参数意义"),
            ]),
            ("graph", "图象与性质", [
                ("graph", "画图象与 k、b 对图象的影响"),
                ("property", "增减性与象限判断"),
            ]),
            ("expression", "表达式与应用", [
                ("solve-k", "待定系数法求解析式"),
                ("word", "一次函数应用（分段计费、行程）"),
            ]),
        ],
        [],
    ),
    "FUN-INV": (
        [
            ("concept", "概念与解析式", [
                ("concept", "反比例函数定义与 k 的意义"),
                ("solve-k", "待定系数法求解析式"),
            ]),
            ("graph", "图象与性质", [
                ("graph", "双曲线图象、象限与增减性"),
                ("area", "k 的几何意义（矩形/三角形面积）"),
            ]),
            ("word", "反比例函数应用", [
                ("word", "实际情境反比例建模"),
            ]),
        ],
        [],
    ),
    "FUN-QUAD": (
        [
            ("concept", "概念与解析式", [
                ("concept", "二次函数定义与一般式"),
                ("forms", "顶点式/交点式/一般式互化"),
            ]),
            ("graph", "图象与性质", [
                ("graph", "开口、对称轴与顶点"),
                ("transform", "图象平移规律"),
                ("property", "增减性与最值"),
            ]),
            ("app", "应用", [
                ("max-min", "实际最值问题（利润、面积）"),
            ]),
        ],
        [("mixed", "二次函数综合题")],
    ),
    "FUN-REL": (
        [
            ("equation-link", "函数与方程", [
                ("root-graph", "图象交点与方程的解"),
                ("discriminant-link", "交点个数与判别式"),
            ]),
            ("ineq-link", "函数与不等式", [
                ("ineq-graph", "用图象解不等式（比较函数大小）"),
            ]),
        ],
        [],
    ),
    "FUN-APP": (
        [
            ("model", "函数建模流程", [
                ("choose-model", "识别变量关系选模型"),
                ("piecewise", "分段函数应用"),
            ]),
            ("optimize", "最值决策", [
                ("optimize", "方案比较与最值决策"),
            ]),
        ],
        [],
    ),
    # ---------------- 图形与几何（GEO） ----------------
    "GEO-3D": (
        [
            ("solid", "认识立体图形", [
                ("classify", "棱柱、棱锥、圆柱、圆锥识别"),
                ("unfold", "展开图与折叠"),
            ]),
            ("view", "三视图入门", [
                ("view", "简单几何体三视图"),
            ]),
        ],
        [],
    ),
    "GEO-BASIC": (
        [
            ("line", "直线、射线与线段", [
                ("line", "线段性质与中点计算"),
            ]),
            ("angle", "角", [
                ("angle", "角的度量、比较与角平分线"),
            ]),
            ("polygon", "多边形初识", [
                ("polygon", "多边形边、角与对角线初步"),
            ]),
        ],
        [],
    ),
    "GEO-PAR": (
        [
            ("intersect", "相交线", [
                ("vertical", "对顶角与邻补角"),
                ("perpendicular", "垂直与点到直线距离"),
            ]),
            ("parallel", "平行线", [
                ("judge", "平行线判定"),
                ("property", "平行线性质求角"),
            ]),
            ("angle-calc", "角度计算综合", [
                ("angle-calc", "拐角/折线模型角度计算"),
            ]),
        ],
        [],
    ),
    "GEO-TRI": (
        [
            ("property", "三角形边角性质", [
                ("side", "三角形三边关系"),
                ("angle", "内角和与外角"),
            ]),
            ("congruent", "全等三角形", [
                ("judge", "全等判定（SSS/SAS/ASA/AAS/HL）"),
                ("use", "用全等证边等、角等"),
            ]),
            ("special", "特殊三角形", [
                ("isosceles", "等腰三角形性质与判定"),
                ("right", "直角三角形性质"),
            ]),
        ],
        [],
    ),
    "GEO-AX": (
        [
            ("concept", "轴对称图形", [
                ("concept", "轴对称识别与对称轴"),
                ("property", "轴对称性质（对应点连线）"),
            ]),
            ("app", "轴对称应用", [
                ("fold", "折叠问题"),
                ("shortest", "最短路径（将军饮马）"),
            ]),
        ],
        [],
    ),
    "GEO-PYTH": (
        [
            ("theorem", "勾股定理", [
                ("compute", "已知两边求第三边"),
                ("converse", "逆定理判定直角"),
            ]),
            ("app", "勾股定理应用", [
                ("app", "实际测量与展开图最短路径"),
                ("grid", "网格与坐标中的勾股"),
            ]),
        ],
        [],
    ),
    "GEO-COORD": (
        [
            ("concept", "坐标系与点的坐标", [
                ("coord", "各象限点坐标特征"),
                ("symmetry", "对称点坐标"),
            ]),
            ("app", "坐标应用", [
                ("distance", "坐标求线段长与图形面积"),
                ("position", "位置确定（方位角+距离）"),
            ]),
        ],
        [],
    ),
    "GEO-TRANS": (
        [
            ("translate", "平移", [
                ("translate-concept", "平移性质"),
                ("translate-coord", "坐标系中的平移"),
            ]),
            ("rotate", "旋转", [
                ("rotate-concept", "旋转性质与中心对称"),
                ("rotate-coord", "旋转坐标计算"),
            ]),
            ("construct", "作图", [
                ("construct", "平移、旋转作图"),
            ]),
        ],
        [],
    ),
    "GEO-QUAD": (
        [
            ("property", "平行四边形性质", [
                ("property", "边、角、对角线性质"),
            ]),
            ("judge", "平行四边形判定", [
                ("judge", "平行四边形判定方法"),
            ]),
            ("midline", "中位线与综合", [
                ("midline", "三角形中位线定理"),
                ("proof", "平行四边形证明综合"),
            ]),
        ],
        [],
    ),
    "GEO-SQ": (
        [
            ("rect", "矩形", [
                ("rect", "矩形性质与判定"),
            ]),
            ("rhombus", "菱形", [
                ("rhombus", "菱形性质与判定"),
            ]),
            ("square", "正方形", [
                ("square", "正方形性质与判定"),
                ("mixed", "特殊四边形综合"),
            ]),
        ],
        [],
    ),
    "GEO-SIM": (
        [
            ("ratio", "比例线段", [
                ("ratio", "比例性质与平行线分线段成比例"),
            ]),
            ("similar", "相似三角形", [
                ("judge", "相似判定"),
                ("property", "相似性质（周长比、面积比）"),
                ("model", "A 字/X 字等相似模型"),
            ]),
            ("app", "相似应用", [
                ("app", "测高测距"),
                ("homothety", "位似"),
            ]),
        ],
        [],
    ),
    "GEO-PROOF": (
        [
            ("format", "证明格式", [
                ("format", "命题、定理与书写规范"),
                ("chain", "执因索果/执果索因推理链"),
            ]),
            ("method", "证明方法", [
                ("aux", "常见辅助线（倍长中线、截长补短）"),
                ("comprehensive", "综合证明题"),
            ]),
        ],
        [],
    ),
    "GEO-TRIG": (
        [
            ("concept", "三角函数定义", [
                ("definition", "正弦、余弦、正切的定义"),
                ("special", "特殊角三角函数值"),
            ]),
            ("solve", "解直角三角形", [
                ("solve", "知边求角、知角求边"),
            ]),
            ("app", "三角函数应用", [
                ("elevation", "仰角、俯角测高"),
                ("slope", "坡度与方位角问题"),
            ]),
        ],
        [],
    ),
    "GEO-CIRC": (
        [
            ("property", "圆的基本性质", [
                ("chord", "垂径定理"),
                ("angle", "圆心角与圆周角定理"),
            ]),
            ("position", "与圆有关的位置关系", [
                ("point-line", "点、直线与圆的位置关系"),
                ("tangent", "切线性质与判定"),
            ]),
            ("calc", "圆中计算", [
                ("arc", "弧长与扇形面积"),
                ("shadow", "阴影面积综合"),
            ]),
        ],
        [],
    ),
    "GEO-PROJ": (
        [
            ("project", "投影", [
                ("parallel", "平行投影与中心投影"),
            ]),
            ("view", "三视图", [
                ("view-draw", "画与读三视图"),
                ("restore", "由三视图还原几何体与计算"),
            ]),
        ],
        [],
    ),
    # ---------------- 统计与概率（STP） ----------------
    "STP-COL": (
        [
            ("collect", "数据收集", [
                ("survey", "普查与抽样调查的选择"),
                ("sample", "样本代表性与总体估计"),
            ]),
            ("chart", "统计图表", [
                ("chart-read", "条形/折线/扇形图读取"),
                ("chart-draw", "频数直方图制作"),
            ]),
        ],
        [],
    ),
    "STP-ANA": (
        [
            ("center", "集中趋势", [
                ("mean", "平均数与加权平均数"),
                ("median-mode", "中位数与众数"),
            ]),
            ("spread", "离散程度", [
                ("variance", "方差计算与意义"),
                ("decision", "用统计量做比较决策"),
            ]),
        ],
        [],
    ),
    "STP-PR1": (
        [
            ("frequency", "频率稳定性", [
                ("frequency", "用频率估计概率"),
            ]),
            ("prob", "等可能事件概率", [
                ("classical", "古典概型计算"),
                ("geometric", "几何概型初步"),
            ]),
        ],
        [],
    ),
    "STP-PR2": (
        [
            ("multi", "两步及以上概率", [
                ("tree", "树状图与列表法"),
                ("with-without", "放回与不放回辨析"),
            ]),
            ("app", "概率应用", [
                ("fairness", "游戏公平性判断与修改"),
                ("estimate", "模拟试验与频率估计"),
            ]),
        ],
        [],
    ),
    "STP-APP": (
        [
            ("combine", "图表综合", [
                ("multi-chart", "多图表信息互补计算"),
                ("complete-chart", "补全统计图"),
            ]),
            ("decision", "统计决策", [
                ("decision", "样本估计总体与方案评价"),
            ]),
        ],
        [],
    ),
    # ---------------- 数学建模（MOD） ----------------
    "MOD-EQ": (
        [
            ("model", "建模流程", [
                ("extract", "从情境提取等量/不等关系"),
                ("build", "设元并列方程（组）/不等式"),
            ]),
            ("verify", "解模与检验", [
                ("verify", "解的合理性检验与作答"),
            ]),
        ],
        [],
    ),
    "MOD-FUN": (
        [
            ("fit", "模型选择与拟合", [
                ("choose", "从数据/图象选择函数模型"),
                ("params", "确定参数并解释意义"),
            ]),
            ("predict", "预测与决策", [
                ("predict", "用模型预测与比较方案"),
            ]),
        ],
        [],
    ),
    "MOD-GEO": (
        [
            ("measure", "间接测量", [
                ("similar-measure", "相似测高测距建模"),
                ("trig-measure", "三角函数测量建模"),
            ]),
            ("optimize", "几何优化", [
                ("path", "最短路径建模"),
            ]),
        ],
        [],
    ),
    "MOD-STA": (
        [
            ("infer", "样本推断", [
                ("estimate", "样本估计总体建模"),
            ]),
            ("compare", "比较与评价", [
                ("compare", "多指标比较决策"),
            ]),
        ],
        [],
    ),
    "MOD-PRJ": (
        [
            ("project", "课题实践", [
                ("design", "方案设计与数据收集计划"),
                ("report", "结论表达与反思"),
            ]),
        ],
        [],
    ),
}

# ZKS 中考专题为引用型节点（KG 文档 §2.6），不展开 L3/L4。
ZKS_UNEXPANDED_L2_IDS: tuple[str, ...] = (
    "ZKS-CALC",
    "ZKS-EQ",
    "ZKS-FUN",
    "ZKS-PRF",
    "ZKS-CIRC",
    "ZKS-STP",
    "ZKS-DYN",
    "ZKS-NEW",
    "ZKS-CAP",
)


def expansion_l3_id(l2_id: str, l3_slug: str) -> str:
    return f"{l2_id}-L3-{l3_slug}"


def expansion_l4_id(l2_id: str, l4_slug: str) -> str:
    return f"{l2_id}-L4-{l4_slug}"


def expanded_l2_ids() -> tuple[str, ...]:
    """L2 ids that carry an L3/L4 expansion (ALG-QUAD handled in fixtures)."""
    return tuple(L34_EXPANSION.keys())
