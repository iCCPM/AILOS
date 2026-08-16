"""In-memory knowledge graph API — graph, not tree-only (T-G1 / R-KG-02)."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

from ailos_domain.knowledge.models import (
    CANONICAL_EDGE_TYPES,
    EdgeType,
    KnowledgeEdge,
    KnowledgePoint,
)


class KnowledgeGraphError(ValueError):
    """Invalid graph mutation or query."""


@dataclass
class KnowledgeGraph:
    """Published knowledge catalog. Supports all 7 edge types; not a tree API."""

    _nodes: dict[str, KnowledgePoint] = field(default_factory=dict)
    _edges: list[KnowledgeEdge] = field(default_factory=list)
    _edge_keys: set[tuple[str, str, str]] = field(default_factory=set)

    def add_node(self, node: KnowledgePoint) -> None:
        if node.id in self._nodes:
            raise KnowledgeGraphError(f"duplicate node id {node.id!r}")
        self._nodes[node.id] = node

    def add_edge(self, edge: KnowledgeEdge) -> None:
        key = (edge.from_id, edge.to_id, edge.type)
        if key in self._edge_keys:
            raise KnowledgeGraphError(f"duplicate edge {key}")
        if edge.from_id not in self._nodes:
            raise KnowledgeGraphError(f"unknown from_id {edge.from_id!r}")
        if edge.to_id not in self._nodes:
            raise KnowledgeGraphError(f"unknown to_id {edge.to_id!r}")
        self._edges.append(edge)
        self._edge_keys.add(key)

    def get_node(self, node_id: str) -> KnowledgePoint | None:
        return self._nodes.get(node_id)

    def require_node(self, node_id: str) -> KnowledgePoint:
        node = self.get_node(node_id)
        if node is None:
            raise KnowledgeGraphError(f"unknown node {node_id!r}")
        return node

    def nodes(
        self, *, level: int | None = None, subject: str | None = None
    ) -> tuple[KnowledgePoint, ...]:
        result = list(self._nodes.values())
        if level is not None:
            result = [n for n in result if n.level == level]
        if subject is not None:
            result = [n for n in result if n.subject == subject]
        return tuple(sorted(result, key=lambda n: n.id))

    def edges(self, *, edge_type: str | EdgeType | None = None) -> tuple[KnowledgeEdge, ...]:
        if edge_type is None:
            return tuple(self._edges)
        value = edge_type.value if isinstance(edge_type, EdgeType) else edge_type
        return tuple(e for e in self._edges if e.type == value)

    def stored_edge_types(self) -> frozenset[str]:
        return frozenset(e.type for e in self._edges)

    def supports_all_canonical_edge_types(self) -> bool:
        """True when API accepts all 7 types (enum coverage), independent of fixture density."""
        return CANONICAL_EDGE_TYPES <= frozenset(EdgeType)

    def _prereq_parents(self) -> dict[str, set[str]]:
        """node -> direct prerequisite from_ids (Prerequisite edges into node)."""
        parents: dict[str, set[str]] = defaultdict(set)
        for edge in self._edges:
            if edge.type == EdgeType.PREREQUISITE.value:
                parents[edge.to_id].add(edge.from_id)
        return parents

    def _prereq_children(self) -> dict[str, set[str]]:
        children: dict[str, set[str]] = defaultdict(set)
        for edge in self._edges:
            if edge.type == EdgeType.PREREQUISITE.value:
                children[edge.from_id].add(edge.to_id)
        return children

    def ancestors(self, node_id: str) -> frozenset[str]:
        """Transitive Prerequisite ancestors (exclusive of node_id)."""
        self.require_node(node_id)
        parents = self._prereq_parents()
        seen: set[str] = set()
        queue: deque[str] = deque(parents.get(node_id, ()))
        while queue:
            current = queue.popleft()
            if current in seen:
                continue
            seen.add(current)
            queue.extend(parents.get(current, ()))
        return frozenset(seen)

    def prerequisite_closure(self, node_id: str) -> frozenset[str]:
        """Ancestors ∪ {node_id} — nodes that must be considered before studying node_id."""
        return self.ancestors(node_id) | {node_id}

    def successors(self, node_id: str) -> frozenset[str]:
        """Direct successors.

        Prefer stored Successor edges; otherwise derive as reverse of Prerequisite
        (OD-EDGE-CANONICAL).
        """
        self.require_node(node_id)
        stored = {
            e.to_id
            for e in self._edges
            if e.type == EdgeType.SUCCESSOR.value and e.from_id == node_id
        }
        if stored:
            return frozenset(stored)
        return frozenset(self._prereq_children().get(node_id, ()))

    def derived_successor_edges(self) -> tuple[KnowledgeEdge, ...]:
        """Project Prerequisite → Successor without mutating storage."""
        return tuple(
            KnowledgeEdge(
                from_id=e.to_id,
                to_id=e.from_id,
                type=EdgeType.SUCCESSOR.value,
            )
            for e in self._edges
            if e.type == EdgeType.PREREQUISITE.value
        )

    def is_dag(self, *, edge_type: str | EdgeType = EdgeType.PREREQUISITE) -> bool:
        """Prerequisite (or chosen) subgraph must be a DAG."""
        value = edge_type.value if isinstance(edge_type, EdgeType) else edge_type
        adjacency: dict[str, set[str]] = defaultdict(set)
        involved: set[str] = set()
        for edge in self._edges:
            if edge.type != value:
                continue
            adjacency[edge.from_id].add(edge.to_id)
            involved.add(edge.from_id)
            involved.add(edge.to_id)
        if not involved:
            return True
        indegree = {n: 0 for n in involved}
        for children in adjacency.values():
            for child in children:
                indegree[child] += 1
        queue: deque[str] = deque(n for n in involved if indegree[n] == 0)
        visited = 0
        while queue:
            node = queue.popleft()
            visited += 1
            for child in adjacency.get(node, ()):
                indegree[child] -= 1
                if indegree[child] == 0:
                    queue.append(child)
        return visited == len(involved)

    def nodes_as_dicts(self) -> list[dict[str, object]]:
        return [n.to_dict() for n in self.nodes()]

    def edges_as_dicts(self) -> list[dict[str, object]]:
        return [e.to_dict() for e in self._edges]
