"""sz_junior_math published fixture + multi-subject placeholder.

Authority:
- docs/SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md §1–§2, §4, §4b
- docs/SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md

L3/L4：ALG-QUAD 为 §4 范例（含 L4 精细 Prerequisite）；其余 43 个非 ZKS
L2 的全量展开见 l34_catalog.py（§4b，owner 2026-08-17 裁决发布）。
ZKS 专题为引用型节点，不展开 L3/L4（KG 文档 §2.6），mastery 维持 l2_fallback。
"""

from __future__ import annotations

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.l34_catalog import (
    L34_EXPANSION,
    expansion_l3_id,
    expansion_l4_id,
)
from ailos_domain.knowledge.models import (
    EdgeType,
    KnowledgeEdge,
    KnowledgePoint,
    KnowledgePointStatus,
)
from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    Stage,
    Subject,
)

_STAGE = Stage.JUNIOR_7_9.value
_SUBJ = Subject.MATHEMATICS.value
_PACK = CONTENT_PACK_SZ_JUNIOR_MATH
_CURR = "义务教育数学课程标准（2022年版）7–9年级"
_STATUS = KnowledgePointStatus.PUBLISHED.value

# --- L1 / L2 catalog (authoritative IDs + names) ---------------------------------

_L1: list[tuple[str, str, str, float]] = [
    # id, name, grade_band_anchor, exam_weight
    ("ALG", "数与代数", "7", 0.35),
    ("FUN", "函数", "8", 0.20),
    ("GEO", "图形与几何", "7", 0.30),
    ("STP", "统计与概率", "7", 0.08),
    ("MOD", "数学建模", "8", 0.04),
    ("ZKS", "中考专题", "9", 0.03),
]

_L2: list[tuple[str, str, str, str]] = [
    # id, parent L1, name, grade
    ("ALG-RAT", "ALG", "有理数及其运算", "7"),
    ("ALG-EXP", "ALG", "整式（字母表示数、加减）", "7"),
    ("ALG-MUL", "ALG", "整式的乘除与乘法公式", "7"),
    ("ALG-FAC", "ALG", "因式分解", "8"),
    ("ALG-FRAC", "ALG", "分式", "8"),
    ("ALG-REAL", "ALG", "实数", "8"),
    ("ALG-RAD", "ALG", "二次根式", "8"),
    ("ALG-EQ1", "ALG", "一元一次方程", "7"),
    ("ALG-EQ2", "ALG", "二元一次方程组", "8"),
    ("ALG-INEQ", "ALG", "一元一次不等式（组）", "8"),
    ("ALG-QUAD", "ALG", "一元二次方程", "9"),
    ("ALG-REASON", "ALG", "代数推理与恒等变形", "7"),
    ("FUN-VAR", "FUN", "变量之间的关系", "7"),
    ("FUN-CON", "FUN", "函数概念与表示", "8"),
    ("FUN-LIN", "FUN", "一次函数", "8"),
    ("FUN-INV", "FUN", "反比例函数", "9"),
    ("FUN-QUAD", "FUN", "二次函数", "9"),
    ("FUN-REL", "FUN", "函数与方程/不等式的关系", "9"),
    ("FUN-APP", "FUN", "函数应用", "8"),
    ("GEO-3D", "GEO", "立体图形与展开/三视图入门", "7"),
    ("GEO-BASIC", "GEO", "基本平面图形（线、角、多边形初识）", "7"),
    ("GEO-PAR", "GEO", "相交线与平行线", "7"),
    ("GEO-TRI", "GEO", "三角形与全等", "7"),
    ("GEO-AX", "GEO", "轴对称", "7"),
    ("GEO-PYTH", "GEO", "勾股定理", "8"),
    ("GEO-COORD", "GEO", "平面直角坐标系与位置", "8"),
    ("GEO-TRANS", "GEO", "平移与旋转", "8"),
    ("GEO-QUAD", "GEO", "平行四边形", "8"),
    ("GEO-SQ", "GEO", "特殊平行四边形", "9"),
    ("GEO-SIM", "GEO", "图形的相似", "9"),
    ("GEO-PROOF", "GEO", "几何证明（推理格式）", "8"),
    ("GEO-TRIG", "GEO", "锐角三角函数", "9"),
    ("GEO-CIRC", "GEO", "圆", "9"),
    ("GEO-PROJ", "GEO", "投影与视图", "9"),
    ("STP-COL", "STP", "数据的收集与表示", "7"),
    ("STP-ANA", "STP", "数据的分析（集中/离散）", "8"),
    ("STP-PR1", "STP", "频率与概率初步", "7"),
    ("STP-PR2", "STP", "概率的进一步认识", "9"),
    ("STP-APP", "STP", "统计决策与图表综合", "8"),
    ("MOD-EQ", "MOD", "方程/不等式建模", "8"),
    ("MOD-FUN", "MOD", "函数建模", "8"),
    ("MOD-GEO", "MOD", "几何度量建模", "9"),
    ("MOD-STA", "MOD", "统计建模", "8"),
    ("MOD-PRJ", "MOD", "综合与实践课题", "9"),
    ("ZKS-CALC", "ZKS", "计算与化简专练", "9"),
    ("ZKS-EQ", "ZKS", "方程与不等式综合", "9"),
    ("ZKS-FUN", "ZKS", "函数图象与性质综合", "9"),
    ("ZKS-PRF", "ZKS", "几何证明专题", "9"),
    ("ZKS-CIRC", "ZKS", "圆与三角综合", "9"),
    ("ZKS-STP", "ZKS", "统计概率应用", "9"),
    ("ZKS-DYN", "ZKS", "动态几何 / 存在性", "9"),
    ("ZKS-NEW", "ZKS", "新定义 / 阅读理解", "9"),
    ("ZKS-CAP", "ZKS", "压轴综合", "9"),
]

_ALG_QUAD_L3: list[tuple[str, str]] = [
    ("ALG-QUAD-L3-concept", "一元二次方程的意义与一般形式"),
    ("ALG-QUAD-L3-solve", "解法（配方/公式/因式分解）"),
    ("ALG-QUAD-L3-disc-roots", "判别式与根的情况、根与系数"),
    ("ALG-QUAD-L3-graph-app", "图象联系与应用题"),
]

# L4 under (parent L3 or None if Derived from L2 only)
_ALG_QUAD_L4: list[tuple[str, str, str | None]] = [
    ("ALG-QUAD-L4-concept", "概念与一般形式", "ALG-QUAD-L3-concept"),
    ("ALG-QUAD-L4-complete-square", "配方法", "ALG-QUAD-L3-solve"),
    ("ALG-QUAD-L4-formula", "公式法", "ALG-QUAD-L3-solve"),
    ("ALG-QUAD-L4-factor", "因式分解法", "ALG-QUAD-L3-solve"),
    ("ALG-QUAD-L4-disc", "判别式", "ALG-QUAD-L3-disc-roots"),
    ("ALG-QUAD-L4-vieta", "根与系数关系", "ALG-QUAD-L3-disc-roots"),
    ("ALG-QUAD-L4-graph", "与二次函数图象（交点）", "ALG-QUAD-L3-graph-app"),
    ("ALG-QUAD-L4-word", "应用题建模", "ALG-QUAD-L3-graph-app"),
    ("ALG-QUAD-L4-mixed", "综合题", None),
]

# Prerequisite pairs from DEPENDENCY_GRAPH (from → to means from is prereq of to)
_PREREQ: list[tuple[str, str]] = [
    # §1 critical chain
    ("ALG-EXP", "ALG-MUL"),
    ("ALG-MUL", "ALG-FAC"),
    ("ALG-FAC", "ALG-QUAD"),
    ("ALG-QUAD", "GEO-COORD"),
    ("GEO-COORD", "FUN-LIN"),
    ("FUN-LIN", "FUN-QUAD"),
    # §2 algebra
    ("ALG-RAT", "ALG-EXP"),
    ("ALG-FAC", "ALG-FRAC"),
    ("ALG-RAT", "ALG-EQ1"),
    ("ALG-EQ1", "ALG-EQ2"),
    ("ALG-EQ1", "ALG-INEQ"),
    ("ALG-RAT", "ALG-REAL"),
    ("ALG-REAL", "ALG-RAD"),
    ("ALG-EQ1", "ALG-QUAD"),
    ("ALG-REAL", "ALG-QUAD"),
    ("ALG-MUL", "ALG-REASON"),
    ("ALG-EQ1", "ZKS-EQ"),
    ("ALG-EQ2", "ZKS-EQ"),
    ("ALG-INEQ", "ZKS-EQ"),
    ("ALG-QUAD", "ZKS-EQ"),
    # §2 ZKS-CALC 计算与化简专练的前置（原孤儿节点，2026-08-17 补）
    ("ALG-RAT", "ZKS-CALC"),
    ("ALG-EXP", "ZKS-CALC"),
    ("ALG-MUL", "ZKS-CALC"),
    ("ALG-FRAC", "ZKS-CALC"),
    ("ALG-RAD", "ZKS-CALC"),
    # §3 functions
    ("ALG-EQ1", "FUN-VAR"),
    ("FUN-VAR", "FUN-CON"),
    ("FUN-CON", "FUN-LIN"),
    ("ALG-EQ1", "FUN-LIN"),
    ("FUN-CON", "FUN-INV"),
    ("ALG-FRAC", "FUN-INV"),
    ("GEO-COORD", "FUN-INV"),
    ("ALG-QUAD", "FUN-QUAD"),
    ("GEO-COORD", "FUN-QUAD"),
    ("FUN-QUAD", "FUN-REL"),
    ("ALG-QUAD", "FUN-REL"),
    ("FUN-LIN", "FUN-APP"),
    ("FUN-INV", "FUN-APP"),
    ("FUN-QUAD", "FUN-APP"),
    ("FUN-APP", "ZKS-FUN"),
    ("FUN-QUAD", "ZKS-CAP"),
    # §4 geometry
    ("GEO-3D", "GEO-BASIC"),
    ("GEO-BASIC", "GEO-PAR"),
    ("GEO-PAR", "GEO-TRI"),
    ("GEO-TRI", "GEO-PROOF"),
    ("GEO-BASIC", "GEO-AX"),
    ("GEO-TRI", "GEO-PYTH"),
    ("ALG-REAL", "GEO-PYTH"),
    ("GEO-BASIC", "GEO-COORD"),
    ("ALG-RAT", "GEO-COORD"),
    ("GEO-AX", "GEO-TRANS"),
    ("GEO-TRI", "GEO-TRANS"),
    ("GEO-TRI", "GEO-QUAD"),
    ("GEO-PAR", "GEO-QUAD"),
    ("GEO-PROOF", "GEO-QUAD"),
    ("GEO-QUAD", "GEO-SQ"),
    ("GEO-TRI", "GEO-SIM"),
    ("GEO-PROOF", "GEO-SIM"),
    ("GEO-PYTH", "GEO-TRIG"),
    ("GEO-SIM", "GEO-TRIG"),
    ("GEO-TRI", "GEO-CIRC"),
    ("GEO-PROOF", "GEO-CIRC"),
    ("GEO-PYTH", "GEO-CIRC"),
    ("GEO-3D", "GEO-PROJ"),
    ("GEO-PROOF", "ZKS-PRF"),
    ("GEO-SQ", "ZKS-PRF"),
    ("GEO-CIRC", "ZKS-PRF"),
    ("GEO-CIRC", "ZKS-CIRC"),
    ("GEO-TRIG", "ZKS-CIRC"),
    ("GEO-TRANS", "ZKS-DYN"),
    ("GEO-SQ", "ZKS-DYN"),
    # §5 stats / modeling
    ("ALG-RAT", "STP-COL"),
    ("STP-COL", "STP-ANA"),
    ("STP-ANA", "STP-APP"),
    ("ALG-RAT", "STP-PR1"),
    ("STP-PR1", "STP-PR2"),
    ("STP-APP", "ZKS-STP"),
    ("ALG-EQ1", "MOD-EQ"),
    ("FUN-LIN", "MOD-FUN"),
    ("GEO-PYTH", "MOD-GEO"),
    ("GEO-TRIG", "MOD-GEO"),
    ("STP-ANA", "MOD-STA"),
    ("MOD-EQ", "MOD-PRJ"),
    ("MOD-FUN", "MOD-PRJ"),
    ("MOD-GEO", "MOD-PRJ"),
    ("MOD-STA", "MOD-PRJ"),
    # L4 fine-grain (fixture): disc before formula usage
    ("ALG-QUAD-L4-disc", "ALG-QUAD-L4-formula"),
    ("ALG-QUAD-L4-concept", "ALG-QUAD-L4-complete-square"),
    ("ALG-QUAD-L4-concept", "ALG-QUAD-L4-formula"),
    ("ALG-QUAD-L4-concept", "ALG-QUAD-L4-factor"),
]

# Other edge-type exemplars (tree is not the only structure)
_EXTRA_EDGES: list[tuple[str, str, str]] = [
    # Transfer: slope intuition ↔ proportional thinking (dep graph §6)
    ("FUN-LIN", "ALG-RAT", EdgeType.TRANSFER.value),
    ("ALG-RAT", "FUN-LIN", EdgeType.TRANSFER.value),
    # Equivalent: function representations (concept ↔ linear as alternate view)
    ("FUN-CON", "FUN-LIN", EdgeType.EQUIVALENT.value),
    # Related: Pythagorean ↔ radicals
    ("GEO-PYTH", "ALG-RAD", EdgeType.RELATED.value),
    # Derived: mixed L4 hangs on L2 across L3s
    ("ALG-QUAD", "ALG-QUAD-L4-mixed", EdgeType.DERIVED.value),
    # Related: 新定义/阅读理解 ← 代数推理（原孤儿节点，2026-08-17 补）
    ("ALG-REASON", "ZKS-NEW", EdgeType.RELATED.value),
]

# ZKS 专题 → 关键 L4 锚点（Related；供考前组卷抽题与 ego 局部网，dep graph §5b）
_ZKS_L4_RELATED: list[tuple[str, str]] = [
    ("ZKS-CALC", "ALG-RAT-L4-mixed-ops"),
    ("ZKS-CALC", "ALG-MUL-L4-formula-use"),
    ("ZKS-CALC", "ALG-FRAC-L4-add-sub"),
    ("ZKS-CALC", "ALG-RAD-L4-add-sub"),
    ("ZKS-EQ", "ALG-EQ2-L4-word"),
    ("ZKS-EQ", "ALG-INEQ-L4-word"),
    ("ZKS-EQ", "ALG-QUAD-L4-word"),
    ("ZKS-FUN", "FUN-LIN-L4-solve-k"),
    ("ZKS-FUN", "FUN-INV-L4-area"),
    ("ZKS-FUN", "FUN-QUAD-L4-max-min"),
    ("ZKS-PRF", "GEO-TRI-L4-use"),
    ("ZKS-PRF", "GEO-PROOF-L4-aux"),
    ("ZKS-PRF", "GEO-PROOF-L4-comprehensive"),
    ("ZKS-CIRC", "GEO-CIRC-L4-tangent"),
    ("ZKS-CIRC", "GEO-CIRC-L4-shadow"),
    ("ZKS-CIRC", "GEO-TRIG-L4-elevation"),
    ("ZKS-STP", "STP-PR2-L4-tree"),
    ("ZKS-STP", "STP-APP-L4-multi-chart"),
    ("ZKS-STP", "STP-APP-L4-decision"),
    ("ZKS-DYN", "GEO-QUAD-L4-proof"),
    ("ZKS-DYN", "GEO-SQ-L4-mixed"),
    ("ZKS-NEW", "ALG-REASON-L4-pattern"),
    ("ZKS-NEW", "ALG-REASON-L4-proof"),
    ("ZKS-CAP", "ALG-QUAD-L4-mixed"),
    ("ZKS-CAP", "FUN-QUAD-L4-mixed"),
    ("ZKS-CAP", "GEO-SIM-L4-model"),
]


def _kp(
    *,
    id: str,
    name: str,
    level: int,
    parent_id: str | None,
    grade: str,
    description: str | None = None,
    difficulty: float = 0.5,
    importance: float = 0.7,
    estimated_learning_time_min: int = 120,
    exam_weight: float | None = None,
    subject: str = _SUBJ,
    content_pack: str | None = _PACK,
    stage: str = _STAGE,
) -> KnowledgePoint:
    return KnowledgePoint(
        id=id,
        subject=subject,
        stage=stage,
        level=level,
        parent_id=parent_id,
        name=name,
        description=description or name,
        grade=grade,
        difficulty=difficulty,
        importance=importance,
        estimated_learning_time_min=estimated_learning_time_min,
        exam_weight=exam_weight,
        content_pack=content_pack,
        status=_STATUS,
        bnup_ref=None,
        curriculum_ref=_CURR if subject == _SUBJ else None,
    )


def _build_math_nodes() -> list[KnowledgePoint]:
    nodes: list[KnowledgePoint] = []
    for nid, name, grade, weight in _L1:
        nodes.append(
            _kp(
                id=nid,
                name=name,
                level=1,
                parent_id=None,
                grade=grade,
                description=f"一级知识域：{name}",
                importance=0.9,
                estimated_learning_time_min=1200,
                exam_weight=weight,
            )
        )
    for nid, parent, name, grade in _L2:
        nodes.append(
            _kp(
                id=nid,
                name=name,
                level=2,
                parent_id=parent,
                grade=grade,
                description=f"二级知识点：{name}",
                importance=0.85 if nid == "ALG-QUAD" else 0.7,
                estimated_learning_time_min=360 if nid == "ALG-QUAD" else 180,
                exam_weight=0.12 if nid == "ALG-QUAD" else None,
            )
        )
    for nid, name in _ALG_QUAD_L3:
        nodes.append(
            _kp(
                id=nid,
                name=name,
                level=3,
                parent_id="ALG-QUAD",
                grade="9",
                description=f"课时：{name}",
                difficulty=0.5,
                importance=0.8,
                estimated_learning_time_min=90,
            )
        )
    for nid, name, l3 in _ALG_QUAD_L4:
        nodes.append(
            _kp(
                id=nid,
                name=name,
                level=4,
                parent_id=l3 if l3 is not None else "ALG-QUAD",
                grade="9",
                description=f"技能单元：{name}",
                difficulty=0.55,
                importance=0.9,
                estimated_learning_time_min=45,
            )
        )
    # Full L3/L4 expansion (§4b): every non-ZKS L2 except ALG-QUAD.
    l2_grade = {nid: grade for nid, _parent, _name, grade in _L2}
    for l2_id, (lessons, derived_l4s) in L34_EXPANSION.items():
        grade = l2_grade[l2_id]
        for l3_slug, l3_name, l4s in lessons:
            l3_id = expansion_l3_id(l2_id, l3_slug)
            nodes.append(
                _kp(
                    id=l3_id,
                    name=l3_name,
                    level=3,
                    parent_id=l2_id,
                    grade=grade,
                    description=f"课时：{l3_name}",
                    difficulty=0.5,
                    importance=0.8,
                    estimated_learning_time_min=90,
                )
            )
            for l4_slug, l4_name in l4s:
                nodes.append(
                    _kp(
                        id=expansion_l4_id(l2_id, l4_slug),
                        name=l4_name,
                        level=4,
                        parent_id=l3_id,
                        grade=grade,
                        description=f"技能单元：{l4_name}",
                        difficulty=0.55,
                        importance=0.9,
                        estimated_learning_time_min=45,
                    )
                )
        for l4_slug, l4_name in derived_l4s:
            nodes.append(
                _kp(
                    id=expansion_l4_id(l2_id, l4_slug),
                    name=l4_name,
                    level=4,
                    parent_id=l2_id,
                    grade=grade,
                    description=f"技能单元：{l4_name}",
                    difficulty=0.55,
                    importance=0.9,
                    estimated_learning_time_min=45,
                )
            )
    return nodes


def _contains_edges() -> list[KnowledgeEdge]:
    edges: list[KnowledgeEdge] = []
    for nid, parent, _name, _grade in _L2:
        edges.append(
            KnowledgeEdge(from_id=parent, to_id=nid, type=EdgeType.CONTAINS.value)
        )
    for nid, _name in _ALG_QUAD_L3:
        edges.append(
            KnowledgeEdge(from_id="ALG-QUAD", to_id=nid, type=EdgeType.CONTAINS.value)
        )
    for nid, _name, l3 in _ALG_QUAD_L4:
        if l3 is None:
            continue
        edges.append(
            KnowledgeEdge(from_id=l3, to_id=nid, type=EdgeType.CONTAINS.value)
        )
    # Full expansion (§4b): L2→L3 and L3→L4 Contains.
    for l2_id, (lessons, _derived) in L34_EXPANSION.items():
        for l3_slug, _l3_name, l4s in lessons:
            l3_id = expansion_l3_id(l2_id, l3_slug)
            edges.append(
                KnowledgeEdge(
                    from_id=l2_id, to_id=l3_id, type=EdgeType.CONTAINS.value
                )
            )
            for l4_slug, _l4_name in l4s:
                edges.append(
                    KnowledgeEdge(
                        from_id=l3_id,
                        to_id=expansion_l4_id(l2_id, l4_slug),
                        type=EdgeType.CONTAINS.value,
                    )
                )
    return edges


def _derived_expansion_edges() -> list[KnowledgeEdge]:
    """L4 综合技能直接挂 L2（Derived，可跨课时）——与 ALG-QUAD-L4-mixed 同构。"""
    edges: list[KnowledgeEdge] = []
    for l2_id, (_lessons, derived_l4s) in L34_EXPANSION.items():
        for l4_slug, _l4_name in derived_l4s:
            edges.append(
                KnowledgeEdge(
                    from_id=l2_id,
                    to_id=expansion_l4_id(l2_id, l4_slug),
                    type=EdgeType.DERIVED.value,
                )
            )
    return edges


def load_sz_junior_math_graph() -> KnowledgeGraph:
    """Published Phase 1 math pack: full L1/L2 + full L3/L4 (§4 + §4b) + 7 edge kinds."""
    graph = KnowledgeGraph()
    for node in _build_math_nodes():
        graph.add_node(node)
    for edge in _contains_edges():
        graph.add_edge(edge)
    for edge in _derived_expansion_edges():
        graph.add_edge(edge)
    for frm, to in _PREREQ:
        graph.add_edge(
            KnowledgeEdge(from_id=frm, to_id=to, type=EdgeType.PREREQUISITE.value)
        )
    for frm, to, typ in _EXTRA_EDGES:
        graph.add_edge(KnowledgeEdge(from_id=frm, to_id=to, type=typ))
    for frm, to in _ZKS_L4_RELATED:
        graph.add_edge(
            KnowledgeEdge(from_id=frm, to_id=to, type=EdgeType.RELATED.value)
        )
    # Explicit Successor sample (also derivable from Prerequisite)
    graph.add_edge(
        KnowledgeEdge(
            from_id="ALG-FAC",
            to_id="ALG-QUAD",
            type=EdgeType.SUCCESSOR.value,
        )
    )
    return graph


def load_multi_subject_catalog() -> KnowledgeGraph:
    """Math pack + non-enabled Physics placeholder nodes (modelable, not Phase-1 dispatch)."""
    graph = load_sz_junior_math_graph()
    physics_l1 = _kp(
        id="PHY",
        name="物理（占位）",
        level=1,
        parent_id=None,
        grade="8",
        subject=Subject.PHYSICS.value,
        content_pack="gd_junior_physics_placeholder",
        stage=Stage.JUNIOR_7_9.value,
        description="跨学科占位 L1，Phase 1 不启用派发",
        exam_weight=None,
    )
    physics_l2 = _kp(
        id="PHY-CIRCUIT",
        name="电路基础（占位）",
        level=2,
        parent_id="PHY",
        grade="9",
        subject=Subject.PHYSICS.value,
        content_pack="gd_junior_physics_placeholder",
        stage=Stage.JUNIOR_7_9.value,
        description="CrossSubject 范例锚点（仅架构占位）",
        exam_weight=None,
    )
    graph.add_node(physics_l1)
    graph.add_node(physics_l2)
    graph.add_edge(
        KnowledgeEdge(from_id="PHY", to_id="PHY-CIRCUIT", type=EdgeType.CONTAINS.value)
    )
    return graph


AUTHORITATIVE_L1_IDS: tuple[str, ...] = tuple(x[0] for x in _L1)
AUTHORITATIVE_L2_IDS: tuple[str, ...] = tuple(x[0] for x in _L2)
ALG_QUAD_L3_IDS: tuple[str, ...] = tuple(x[0] for x in _ALG_QUAD_L3)
ALG_QUAD_L4_IDS: tuple[str, ...] = tuple(x[0] for x in _ALG_QUAD_L4)

# §4b full expansion IDs (ALG-QUAD excluded — constants above stay authoritative).
EXPANSION_L3_IDS: tuple[str, ...] = tuple(
    expansion_l3_id(l2, slug)
    for l2, (lessons, _d) in L34_EXPANSION.items()
    for slug, _name, _l4s in lessons
)
EXPANSION_L4_IDS: tuple[str, ...] = tuple(
    expansion_l4_id(l2, slug)
    for l2, (lessons, derived) in L34_EXPANSION.items()
    for slug in [s for _s3, _n3, l4s in lessons for s, _n4 in l4s]
    + [s for s, _n in derived]
)
