import {
  bloomToColorTone,
  coverageToColorTone,
  type BloomColorTone,
  type BloomLevel,
  type GoalPortraitL4Cell,
  type GoalPortraitView,
  type KnowledgePoint,
  type MasteryState,
} from "@ailos/contracts";

const BLOOM_RANK: Record<BloomLevel, number> = {
  recall: 1,
  understand: 2,
  apply: 3,
  analyze: 4,
  evaluate: 5,
  create: 6,
};

export type LeafInfo = {
  id: string;
  verified_highest_bloom: BloomLevel | null;
  target_bloom_level: BloomLevel | null;
  lit: boolean;
};

export type NodeCoverage = {
  lit_count: number;
  total_count: number;
  tone: BloomColorTone;
};

export function childrenOf(
  points: KnowledgePoint[],
  parentId: string | null,
  level?: number,
): KnowledgePoint[] {
  return points.filter(
    (kp) =>
      kp.parent_id === parentId && (level === undefined || kp.level === level),
  );
}

function buildTargetByL4(portrait: GoalPortraitView): Map<string, BloomLevel> {
  const map = new Map<string, BloomLevel>();
  for (const profile of portrait.goal.subject_target_profiles) {
    for (const topic of profile.topic_targets) {
      for (const id of topic.target_l4_ids) {
        map.set(id, topic.target_bloom_level);
      }
    }
  }
  return map;
}

function buildCellById(portrait: GoalPortraitView): Map<string, GoalPortraitL4Cell> {
  return new Map(
    portrait.topics.flatMap((t) =>
      t.cells.map((c) => [c.knowledge_point_id, c] as const),
    ),
  );
}

function buildL2Target(
  portrait: GoalPortraitView,
): Map<string, { target: BloomLevel; l4Ids: string[] }> {
  const map = new Map<string, { target: BloomLevel; l4Ids: string[] }>();
  for (const profile of portrait.goal.subject_target_profiles) {
    for (const topic of profile.topic_targets) {
      map.set(topic.l2_id, {
        target: topic.target_bloom_level,
        l4Ids: [...topic.target_l4_ids],
      });
    }
  }
  return map;
}

function isLit(
  verified: BloomLevel | null,
  target: BloomLevel | null,
): boolean {
  if (!verified || !target) return false;
  return BLOOM_RANK[verified] >= BLOOM_RANK[target];
}

/** Structural leaves under node: L4s when present; else terminal L2/L3 (l2_fallback). */
export function structuralLeavesUnder(
  points: KnowledgePoint[],
  rootId: string,
): KnowledgePoint[] {
  const byParent = new Map<string | null, KnowledgePoint[]>();
  for (const kp of points) {
    const list = byParent.get(kp.parent_id) ?? [];
    list.push(kp);
    byParent.set(kp.parent_id, list);
  }

  const descendants: KnowledgePoint[] = [];
  const stack = [...(byParent.get(rootId) ?? [])];
  while (stack.length) {
    const cur = stack.pop()!;
    descendants.push(cur);
    for (const child of byParent.get(cur.id) ?? []) stack.push(child);
  }

  const l4s = descendants.filter((d) => d.level === 4);
  if (l4s.length > 0) return l4s;

  const terminals: KnowledgePoint[] = [];
  const walk = (id: string) => {
    const kids = byParent.get(id) ?? [];
    if (kids.length === 0) {
      const self = points.find((p) => p.id === id);
      if (self) terminals.push(self);
      return;
    }
    for (const k of kids) walk(k.id);
  };
  walk(rootId);
  return terminals;
}

/**
 * Countable leaves for §7b.6: prefer subject_target_profiles L4 set when the
 * subtree intersects a topic target; otherwise structural leaves / l2_fallback.
 */
export function countableLeavesUnder(
  points: KnowledgePoint[],
  rootId: string,
  portrait: GoalPortraitView,
): LeafInfo[] {
  const cells = buildCellById(portrait);
  const targetByL4 = buildTargetByL4(portrait);
  const l2Targets = buildL2Target(portrait);
  const structural = structuralLeavesUnder(points, rootId);

  const root = points.find((p) => p.id === rootId);
  const ancestorL2Ids = new Set<string>();
  if (root?.level === 2) ancestorL2Ids.add(root.id);
  for (const leaf of structural) {
    let cur: KnowledgePoint | undefined = leaf;
    while (cur) {
      if (cur.level === 2) ancestorL2Ids.add(cur.id);
      cur = cur.parent_id
        ? points.find((p) => p.id === cur!.parent_id)
        : undefined;
    }
  }
  if (root && root.level >= 2) {
    let cur: KnowledgePoint | undefined = root;
    while (cur) {
      if (cur.level === 2) ancestorL2Ids.add(cur.id);
      cur = cur.parent_id
        ? points.find((p) => p.id === cur!.parent_id)
        : undefined;
    }
  }

  const targetedL4 = new Set<string>();
  for (const l2Id of ancestorL2Ids) {
    const t = l2Targets.get(l2Id);
    if (t) for (const id of t.l4Ids) targetedL4.add(id);
  }

  const leafPoints =
    targetedL4.size > 0
      ? structural.filter((p) => p.level === 4 && targetedL4.has(p.id))
      : structural;

  return leafPoints.map((kp) => {
    const cell = cells.get(kp.id);
    if (cell) {
      return {
        id: kp.id,
        verified_highest_bloom: cell.verified_highest_bloom,
        target_bloom_level: cell.target_bloom_level,
        lit: cell.lit,
      };
    }
    const target = targetByL4.get(kp.id) ?? null;
    return {
      id: kp.id,
      verified_highest_bloom: null,
      target_bloom_level: target,
      lit: isLit(null, target),
    };
  });
}

export function coverageFor(
  points: KnowledgePoint[],
  nodeId: string,
  portrait: GoalPortraitView,
): NodeCoverage {
  const leaves = countableLeavesUnder(points, nodeId, portrait);
  const lit_count = leaves.filter((l) => l.lit).length;
  const total_count = leaves.length;
  return {
    lit_count,
    total_count,
    tone: coverageToColorTone(lit_count, total_count),
  };
}

export function leafToneFor(
  leafId: string,
  portrait: GoalPortraitView,
): { tone: BloomColorTone; cell: GoalPortraitL4Cell | null; lit: boolean } {
  const cell =
    portrait.topics
      .flatMap((t) => t.cells)
      .find((c) => c.knowledge_point_id === leafId) ?? null;
  return {
    tone: bloomToColorTone(cell?.verified_highest_bloom ?? null),
    cell,
    lit: cell?.lit ?? false,
  };
}

export function masteryFor(
  states: MasteryState[],
  knowledgePointId: string,
): MasteryState | null {
  return states.find((s) => s.knowledge_point_id === knowledgePointId) ?? null;
}

export function hasLowerLevelChildren(
  points: KnowledgePoint[],
  nodeId: string,
): boolean {
  return points.some((kp) => kp.parent_id === nodeId);
}
