"""Critical Learning Chain — CCPM §3 MVP deterministic algorithm (T-CCPM1).

1. T = Goal target KPs (exam-weight ordered)
2. P = prerequisite closure ∪ T
3. U = { n ∈ P | unmastered OR forgetting-red }
4. Prerequisite subgraph on U
5. Critical chain = weighted longest path
   weight = estimated_learning_time × (1 − display_mastery) × exam_weight
6. If Drum target ∉ chain, merge and recompute

Illegal: textbook chapter order; plan without a chain.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Mapping, Sequence

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import EdgeType, KnowledgePoint
from ailos_domain.planning.errors import (
    CriticalChainError,
    CyclicPrerequisiteError,
    EmptyCriticalChainError,
)
from ailos_domain.planning.models import (
    DEFAULT_MASTERY_THRESHOLD,
    CriticalLearningChain,
)


def _exam_weight(node: KnowledgePoint) -> float:
    if node.exam_weight is not None:
        return float(node.exam_weight)
    return float(node.importance) if node.importance > 0 else 1.0


def _node_weight(
    node: KnowledgePoint,
    display_mastery: float,
) -> float:
    mastery = max(0.0, min(1.0, display_mastery))
    return float(node.estimated_learning_time_min) * (1.0 - mastery) * _exam_weight(node)


def resolve_goal_targets(
    graph: KnowledgeGraph,
    domain_ids: Sequence[str],
    *,
    exam_weight_order: bool = True,
) -> tuple[str, ...]:
    """T = Goal-bound target KPs; optionally sort by descending mid-exam weight."""
    targets: list[str] = []
    seen: set[str] = set()
    for kid in domain_ids:
        graph.require_node(kid)
        if kid not in seen:
            seen.add(kid)
            targets.append(kid)
    if not targets:
        raise CriticalChainError("Goal domain_ids empty — cannot form T")
    if exam_weight_order:
        targets.sort(key=lambda nid: _exam_weight(graph.require_node(nid)), reverse=True)
    return tuple(targets)


def prerequisite_union_closure(
    graph: KnowledgeGraph,
    targets: Sequence[str],
) -> frozenset[str]:
    """P = ∪_{t∈T} prerequisite_closure(t)."""
    if not graph.is_dag(edge_type=EdgeType.PREREQUISITE):
        raise CyclicPrerequisiteError("Prerequisite subgraph has a cycle")
    out: set[str] = set()
    for t in targets:
        out |= set(graph.prerequisite_closure(t))
    return frozenset(out)


def select_unresolved(
    p_nodes: frozenset[str],
    *,
    display_mastery: Mapping[str, float],
    forgetting_red_ids: frozenset[str] | set[str] = frozenset(),
    mastery_threshold: float = DEFAULT_MASTERY_THRESHOLD,
) -> frozenset[str]:
    """U = unmastered ∪ forgetting-red within P."""
    u: set[str] = set()
    for nid in p_nodes:
        mastery = float(display_mastery.get(nid, 0.0))
        if mastery < mastery_threshold or nid in forgetting_red_ids:
            u.add(nid)
    return frozenset(u)


def _prereq_edges_in_u(
    graph: KnowledgeGraph,
    u_nodes: frozenset[str],
) -> dict[str, set[str]]:
    """Adjacency: from → to for Prerequisite edges with both ends in U."""
    adj: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges(edge_type=EdgeType.PREREQUISITE):
        if edge.from_id in u_nodes and edge.to_id in u_nodes:
            adj[edge.from_id].add(edge.to_id)
    return adj


def weighted_longest_path(
    graph: KnowledgeGraph,
    u_nodes: frozenset[str],
    targets: Sequence[str],
    *,
    display_mastery: Mapping[str, float],
    must_include: str | None = None,
) -> tuple[tuple[str, ...], tuple[float, ...]]:
    """Deterministic weighted longest path on U toward any target in T∩U.

    Tie-break: lexicographically greater path tuple wins (stable, testable).
    If ``must_include`` is set (Drum merge), prefer paths containing that node;
    fall back to the longest path ending at ``must_include``.
    """
    if not u_nodes:
        raise EmptyCriticalChainError("U is empty — no critical chain")
    if must_include is not None and must_include not in u_nodes:
        raise CriticalChainError(f"must_include {must_include!r} not in U")

    weights = {
        nid: _node_weight(graph.require_node(nid), float(display_mastery.get(nid, 0.0)))
        for nid in u_nodes
    }
    adj = _prereq_edges_in_u(graph, u_nodes)
    preds: dict[str, set[str]] = defaultdict(set)
    for frm, tos in adj.items():
        for to in tos:
            preds[to].add(frm)

    # Kahn topo
    indeg = {n: len(preds.get(n, ())) for n in u_nodes}
    queue = deque(sorted(n for n, d in indeg.items() if d == 0))
    order: list[str] = []
    while queue:
        n = queue.popleft()
        order.append(n)
        for m in sorted(adj.get(n, ())):
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) != len(u_nodes):
        raise CyclicPrerequisiteError("U Prerequisite subgraph is cyclic")

    # DP: best path score ending at node, and predecessor
    best_score: dict[str, float] = {n: weights[n] for n in u_nodes}
    best_path_key: dict[str, tuple[str, ...]] = {n: (n,) for n in u_nodes}

    for n in order:
        for m in sorted(adj.get(n, ())):
            cand_score = best_score[n] + weights[m]
            cand_path = best_path_key[n] + (m,)
            if cand_score > best_score[m] + 1e-12 or (
                abs(cand_score - best_score[m]) <= 1e-12
                and cand_path > best_path_key[m]
            ):
                best_score[m] = cand_score
                best_path_key[m] = cand_path

    candidates = [t for t in targets if t in u_nodes]
    if not candidates:
        candidates = list(u_nodes)

    if must_include is not None:
        via = [t for t in candidates if must_include in best_path_key[t]]
        if via:
            candidates = via
        else:
            candidates = [must_include]

    end = max(candidates, key=lambda t: (best_score[t], best_path_key[t]))
    path = best_path_key[end]
    path_weights = tuple(weights[n] for n in path)
    return path, path_weights


def build_critical_chain(
    graph: KnowledgeGraph,
    domain_ids: Sequence[str],
    *,
    display_mastery: Mapping[str, float],
    forgetting_red_ids: frozenset[str] | set[str] = frozenset(),
    mastery_threshold: float = DEFAULT_MASTERY_THRESHOLD,
    drum_target_id: str | None = None,
) -> CriticalLearningChain:
    """CCPM §3 full MVP. Raises EmptyCriticalChainError if no legal chain."""
    targets = resolve_goal_targets(graph, domain_ids)
    target_set = frozenset(targets)
    drum_merged = False

    def _compute(
        t_ids: Sequence[str],
        *,
        require_include: str | None = None,
    ) -> CriticalLearningChain:
        p = prerequisite_union_closure(graph, t_ids)
        u = select_unresolved(
            p,
            display_mastery=display_mastery,
            forgetting_red_ids=forgetting_red_ids,
            mastery_threshold=mastery_threshold,
        )
        if not u:
            raise EmptyCriticalChainError(
                "all nodes in P are mastered and not forgetting-red — no chain"
            )
        if require_include and require_include in u:
            path, weights = weighted_longest_path(
                graph,
                u,
                t_ids,
                display_mastery=display_mastery,
                must_include=require_include,
            )
        else:
            path, weights = weighted_longest_path(
                graph, u, t_ids, display_mastery=display_mastery
            )
        return CriticalLearningChain(
            node_ids=path,
            weights=weights,
            target_ids=frozenset(t_ids),
            unresolved_ids=u,
            drum_merged=drum_merged,
        )

    chain = _compute(targets)

    if drum_target_id and drum_target_id not in chain.node_ids:
        graph.require_node(drum_target_id)
        drum_merged = True
        merged_targets = tuple(dict.fromkeys([*targets, drum_target_id]))
        chain = _compute(merged_targets, require_include=drum_target_id)
        chain = CriticalLearningChain(
            node_ids=chain.node_ids,
            weights=chain.weights,
            target_ids=chain.target_ids,
            unresolved_ids=chain.unresolved_ids,
            drum_merged=True,
        )

    if not chain.node_ids:
        raise EmptyCriticalChainError("critical chain empty")
    # Sanity: chain nodes ⊆ U
    if not set(chain.node_ids) <= set(chain.unresolved_ids):
        raise CriticalChainError("chain nodes must be subset of U")
    del target_set
    return chain


# Documented minimal path for 整式 → … → 二次函数 (DEPENDENCY_GRAPH §1 / §7.1).
QUAD_CHAIN_MIN_PATH: tuple[str, ...] = (
    "ALG-EXP",
    "ALG-MUL",
    "ALG-FAC",
    "ALG-QUAD",
    "FUN-QUAD",
)


def assert_chain_covers_min_path(
    chain: CriticalLearningChain,
    min_path: Sequence[str] = QUAD_CHAIN_MIN_PATH,
) -> None:
    """Prove chain contains the documented subsequence (order-preserving)."""
    it = iter(chain.node_ids)
    for needed in min_path:
        for node in it:
            if node == needed:
                break
        else:
            raise CriticalChainError(
                f"critical chain {list(chain.node_ids)} missing required "
                f"subsequence node {needed!r} from {list(min_path)}"
            )
