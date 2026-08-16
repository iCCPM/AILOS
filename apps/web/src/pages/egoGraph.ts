import type { KnowledgeEdge, KnowledgePoint } from "@ailos/contracts";

/** Student-facing edge types (PRODUCT_MODEL §7b ego graph). */
export const STUDENT_EDGE_TYPES = ["Contains", "Prerequisite", "Related"] as const;
export type StudentEdgeType = (typeof STUDENT_EDGE_TYPES)[number];

/** Edge types used to expand relational 1–2 hop neighborhood (not tree Contains). */
const RELATIONAL_EDGE_TYPES = new Set([
  "Prerequisite",
  "Successor",
  "Related",
]);

export const STUDENT_EDGE_LABEL_ZH: Record<StudentEdgeType, string> = {
  Contains: "包含",
  Prerequisite: "前置",
  Related: "相关",
};

export type EgoEdge = {
  from_id: string;
  to_id: string;
  type: StudentEdgeType;
};

export type EgoGraphModel = {
  center_id: string;
  node_ids: string[];
  hops: Map<string, number>;
  edges: EgoEdge[];
};

function isStudentEdgeType(type: string): type is StudentEdgeType {
  return (STUDENT_EDGE_TYPES as readonly string[]).includes(type);
}

/**
 * Build 1–2 hop ego neighborhood:
 * - parent chain (up to maxHops)
 * - direct children (子层)
 * - Prerequisite / Successor / Related walks up to maxHops
 * Student-view edges among the set: Contains / Prerequisite / Related only.
 */
export function buildEgoGraph(
  centerId: string,
  points: KnowledgePoint[],
  edges: KnowledgeEdge[],
  maxHops = 2,
): EgoGraphModel {
  const byId = new Map(points.map((p) => [p.id, p]));
  if (!byId.has(centerId)) {
    return { center_id: centerId, node_ids: [], hops: new Map(), edges: [] };
  }

  const childrenByParent = new Map<string, string[]>();
  for (const p of points) {
    if (!p.parent_id) continue;
    const list = childrenByParent.get(p.parent_id) ?? [];
    list.push(p.id);
    childrenByParent.set(p.parent_id, list);
  }

  const hops = new Map<string, number>();
  hops.set(centerId, 0);

  // Parent chain
  let walk = byId.get(centerId);
  let depth = 0;
  while (walk?.parent_id && depth < maxHops) {
    const pid = walk.parent_id;
    const nextHop = depth + 1;
    const prev = hops.get(pid);
    if (prev === undefined || nextHop < prev) hops.set(pid, nextHop);
    walk = byId.get(pid);
    depth += 1;
  }

  // Direct children (子层); if maxHops >= 2 also include grandchildren once.
  for (const cid of childrenByParent.get(centerId) ?? []) {
    hops.set(cid, 1);
    if (maxHops >= 2) {
      for (const gid of childrenByParent.get(cid) ?? []) {
        if (!hops.has(gid)) hops.set(gid, 2);
      }
    }
  }

  // Relational adjacency (prereq / successor / related / contains for discovery links)
  const relAdj = new Map<string, Set<string>>();
  const touch = (a: string, b: string) => {
    if (!relAdj.has(a)) relAdj.set(a, new Set());
    if (!relAdj.has(b)) relAdj.set(b, new Set());
    relAdj.get(a)!.add(b);
    relAdj.get(b)!.add(a);
  };
  for (const e of edges) {
    if (!RELATIONAL_EDGE_TYPES.has(e.type)) continue;
    if (!byId.has(e.from_id) || !byId.has(e.to_id)) continue;
    touch(e.from_id, e.to_id);
  }

  const queue: Array<{ id: string; hop: number }> = [{ id: centerId, hop: 0 }];
  const seenRel = new Set<string>([centerId]);
  while (queue.length) {
    const { id, hop } = queue.shift()!;
    if (hop >= maxHops) continue;
    for (const nb of relAdj.get(id) ?? []) {
      // Prefer not to flood via Contains into deep tree — only take relational
      // neighbors that are not already in the parent/child cone beyond grandchild.
      const next = hop + 1;
      const prev = hops.get(nb);
      if (prev !== undefined && prev <= next) {
        if (!seenRel.has(nb) && next <= maxHops) {
          // already closer via tree; still allow further relational expansion
        }
      } else if (prev === undefined || next < prev) {
        hops.set(nb, next);
      }
      if (!seenRel.has(nb) && next <= maxHops) {
        seenRel.add(nb);
        queue.push({ id: nb, hop: next });
      }
    }
  }

  const node_ids = [...hops.keys()];
  const nodeSet = new Set(node_ids);
  const studentEdges: EgoEdge[] = [];
  const seen = new Set<string>();
  for (const e of edges) {
    if (!isStudentEdgeType(e.type)) continue;
    if (!nodeSet.has(e.from_id) || !nodeSet.has(e.to_id)) continue;
    const key = `${e.from_id}|${e.to_id}|${e.type}`;
    if (seen.has(key)) continue;
    seen.add(key);
    studentEdges.push({ from_id: e.from_id, to_id: e.to_id, type: e.type });
  }

  return { center_id: centerId, node_ids, hops, edges: studentEdges };
}

export type EgoLayoutNode = {
  id: string;
  x: number;
  y: number;
  hop: number;
  role: "center" | "parent" | "child" | "prereq" | "other";
};

export type EgoLayout = {
  width: number;
  height: number;
  nodes: EgoLayoutNode[];
};

/** Half-extents used when fitting node rects into the viewBox. */
export const EGO_NODE_W = 118;
export const EGO_NODE_H = 44;
export const EGO_VIEW_PAD = 28;

function classifyRole(
  id: string,
  centerId: string,
  byId: Map<string, KnowledgePoint>,
  edges: KnowledgeEdge[],
): EgoLayoutNode["role"] {
  if (id === centerId) return "center";
  const center = byId.get(centerId);
  const node = byId.get(id);
  if (!center || !node) return "other";

  // Parent chain
  let walk: KnowledgePoint | undefined = center;
  while (walk?.parent_id) {
    if (walk.parent_id === id) return "parent";
    walk = byId.get(walk.parent_id);
  }
  // Child / descendant via parent_id
  walk = node;
  while (walk?.parent_id) {
    if (walk.parent_id === centerId) return "child";
    walk = byId.get(walk.parent_id);
  }
  // Prerequisite: neighbor → center means neighbor is prereq of center
  for (const e of edges) {
    if (e.type !== "Prerequisite") continue;
    if (e.to_id === centerId && e.from_id === id) return "prereq";
    if (e.from_id === centerId && e.to_id === id) return "other"; // successor-ish
  }
  return "other";
}

function distribute(count: number, start: number, end: number): number[] {
  if (count <= 0) return [];
  if (count === 1) return [(start + end) / 2];
  const step = (end - start) / (count - 1);
  return Array.from({ length: count }, (_, i) => start + step * i);
}

/** Layered layout: parents up, children down, prereqs left, other right. */
export function layoutEgoGraph(
  model: EgoGraphModel,
  points: KnowledgePoint[],
  allEdges: KnowledgeEdge[],
  width = 720,
  height = 400,
): EgoLayout {
  const byId = new Map(points.map((p) => [p.id, p]));

  const buckets: Record<Exclude<EgoLayoutNode["role"], "center">, string[]> = {
    parent: [],
    child: [],
    prereq: [],
    other: [],
  };

  for (const id of model.node_ids) {
    if (id === model.center_id) continue;
    const role = classifyRole(id, model.center_id, byId, allEdges);
    if (role === "center") continue;
    buckets[role].push(id);
  }

  // Stable order by name
  const nameOf = (id: string) => byId.get(id)?.name ?? id;
  for (const key of Object.keys(buckets) as (keyof typeof buckets)[]) {
    buckets[key].sort((a, b) => nameOf(a).localeCompare(nameOf(b), "zh"));
  }

  const rowGap = EGO_NODE_H + 10;
  const colGap = EGO_NODE_W + 16;
  const needH = Math.max(
    height,
    EGO_VIEW_PAD * 2 +
      Math.max(buckets.prereq.length, buckets.other.length, 1) * rowGap +
      80,
  );
  const needW = Math.max(
    width,
    EGO_VIEW_PAD * 2 +
      Math.max(buckets.parent.length, buckets.child.length, 1) * (EGO_NODE_W * 0.55) +
      160,
  );
  // Prefer taller canvas for side stacks so fit-scale doesn't crush labels together.
  height = needH;
  width = needW;

  const cx = width / 2;
  const cy = height / 2;

  const nodes: EgoLayoutNode[] = [
    {
      id: model.center_id,
      x: cx,
      y: cy,
      hop: 0,
      role: "center",
    },
  ];

  const padX = EGO_NODE_W / 2 + EGO_VIEW_PAD;
  const padY = EGO_NODE_H / 2 + EGO_VIEW_PAD;

  const parentXs = distribute(buckets.parent.length, padX, width - padX);
  buckets.parent.forEach((id, i) => {
    const hop = model.hops.get(id) ?? 1;
    nodes.push({
      id,
      x: parentXs[i]!,
      y: padY + (hop - 1) * 28,
      hop,
      role: "parent",
    });
  });

  const childXs = distribute(buckets.child.length, padX, width - padX);
  buckets.child.forEach((id, i) => {
    const hop = model.hops.get(id) ?? 1;
    nodes.push({
      id,
      x: childXs[i]!,
      y: height - padY - (hop - 1) * 28,
      hop,
      role: "child",
    });
  });

  const prereqYs = distribute(buckets.prereq.length, padY + 40, height - padY - 40);
  buckets.prereq.forEach((id, i) => {
    const hop = model.hops.get(id) ?? 1;
    const col = Math.floor(i / Math.max(buckets.prereq.length, 1));
    nodes.push({
      id,
      x: padX + (hop - 1) * 36 + col * colGap * 0,
      y: prereqYs[i]!,
      hop,
      role: "prereq",
    });
  });

  // Stack "other" in one or two columns when many successors fan out.
  const otherCols = buckets.other.length > 10 ? 2 : 1;
  const perCol = Math.ceil(buckets.other.length / otherCols);
  buckets.other.forEach((id, i) => {
    const hop = model.hops.get(id) ?? 1;
    const col = Math.floor(i / perCol);
    const row = i % perCol;
    const colYs = distribute(perCol, padY + 40, height - padY - 40);
    nodes.push({
      id,
      x: width - padX - (hop - 1) * 36 - col * colGap,
      y: colYs[row]!,
      hop,
      role: "other",
    });
  });

  fitNodesIntoView(nodes, width, height, EGO_VIEW_PAD);
  return { width, height, nodes };
}

/** Scale + translate so every node rect sits inside the viewBox with padding. */
export function fitNodesIntoView(
  nodes: EgoLayoutNode[],
  width: number,
  height: number,
  pad: number,
  nodeW = EGO_NODE_W,
  nodeH = EGO_NODE_H,
): void {
  if (nodes.length === 0) return;
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const n of nodes) {
    minX = Math.min(minX, n.x - nodeW / 2);
    maxX = Math.max(maxX, n.x + nodeW / 2);
    minY = Math.min(minY, n.y - nodeH / 2);
    maxY = Math.max(maxY, n.y + nodeH / 2);
  }
  const contentW = Math.max(maxX - minX, 1);
  const contentH = Math.max(maxY - minY, 1);
  const targetW = Math.max(width - pad * 2, 1);
  const targetH = Math.max(height - pad * 2, 1);
  const scale = Math.min(1, targetW / contentW, targetH / contentH);
  const midX = (minX + maxX) / 2;
  const midY = (minY + maxY) / 2;
  for (const n of nodes) {
    n.x = width / 2 + (n.x - midX) * scale;
    n.y = height / 2 + (n.y - midY) * scale;
  }
}

/** Resolve Miller-column selection path for a clicked graph node. */
export function drillSelectionForNode(
  nodeId: string,
  points: KnowledgePoint[],
): {
  l1: string | null;
  l2: string | null;
  l3: string | null;
  leaf: string | null;
} {
  const byId = new Map(points.map((p) => [p.id, p]));
  const target = byId.get(nodeId);
  if (!target) return { l1: null, l2: null, l3: null, leaf: null };

  const chain: KnowledgePoint[] = [];
  let cur: KnowledgePoint | undefined = target;
  while (cur) {
    chain.unshift(cur);
    cur = cur.parent_id ? byId.get(cur.parent_id) : undefined;
  }

  const l1 = chain.find((n) => n.level === 1)?.id ?? null;
  const l2 = chain.find((n) => n.level === 2)?.id ?? null;
  const l3 = chain.find((n) => n.level === 3)?.id ?? null;
  const l4 = chain.find((n) => n.level === 4)?.id ?? null;

  const hasKids = (id: string) => points.some((p) => p.parent_id === id);

  let leaf: string | null = null;
  if (l4) leaf = l4;
  else if (target.level === 3 && !hasKids(target.id)) leaf = target.id;
  else if (target.level === 2 && !hasKids(target.id)) leaf = target.id;

  return { l1, l2, l3, leaf };
}
