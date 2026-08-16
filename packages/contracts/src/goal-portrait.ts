/**
 * Goal portrait / Bloom tone — PRODUCT_MODEL §7b + DOMAIN_MODEL LearningGoal.
 * Panorama L1/L2 IDs must match SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md §1–§2.
 */

import type { ParentGoalScoreConfig } from "./today-extras.js";

/** Bloom levels aligned with DATABASE_SCHEMA skill.bloom_level */
export type BloomLevel =
  | "recall"
  | "understand"
  | "apply"
  | "analyze"
  | "evaluate"
  | "create";

/**
 * Student-facing green-ramp tones (PRODUCT_MODEL §7b).
 * evaluate/create may exist in matrix but portrait ramp stops at analyze for P1.
 * `none` = 未开始 / L4 待展开（禁止用红表示掌握不足）。
 */
export type BloomColorTone = "none" | "recall" | "understand" | "apply" | "analyze";

export const BLOOM_LEVELS: readonly BloomLevel[] = [
  "recall",
  "understand",
  "apply",
  "analyze",
  "evaluate",
  "create",
] as const;

export const BLOOM_COLOR_TONES: readonly BloomColorTone[] = [
  "none",
  "recall",
  "understand",
  "apply",
  "analyze",
] as const;

export const BLOOM_TONE_LABEL_ZH: Record<BloomColorTone, string> = {
  none: "未开始",
  recall: "记忆",
  understand: "理解",
  apply: "应用",
  analyze: "分析",
};

/** Map verified bloom → portrait tone (null / unknown → none). */
export function bloomToColorTone(level: BloomLevel | null | undefined): BloomColorTone {
  if (!level) return "none";
  if (level === "recall") return "recall";
  if (level === "understand") return "understand";
  if (level === "apply") return "apply";
  if (level === "analyze" || level === "evaluate" || level === "create") return "analyze";
  return "none";
}

const BLOOM_RANK: Record<BloomLevel, number> = {
  recall: 1,
  understand: 2,
  apply: 3,
  analyze: 4,
  evaluate: 5,
  create: 6,
};

/** Highest verified bloom among cells → panorama summary tone. */
export function summarizeBloomTone(
  blooms: Array<BloomLevel | null | undefined>,
): BloomColorTone {
  let best: BloomLevel | null = null;
  for (const b of blooms) {
    if (!b) continue;
    if (!best || BLOOM_RANK[b] > BLOOM_RANK[best]) best = b;
  }
  return bloomToColorTone(best);
}

/**
 * PRODUCT_MODEL §7b.6 — aggregate coverage → same green ramp as leaf Bloom tones.
 * Bands: 0% none; 1–25% recall; 26–50% understand; 51–75% apply; 76–100% analyze.
 * Must render with 「已达标 x/y」; never invent a separate opacity ramp.
 */
export function coverageToColorTone(litCount: number, totalCount: number): BloomColorTone {
  if (totalCount <= 0 || litCount <= 0) return "none";
  const pct = (litCount / totalCount) * 100;
  if (pct <= 25) return "recall";
  if (pct <= 50) return "understand";
  if (pct <= 75) return "apply";
  return "analyze";
}

/** Student-facing labels for §7b.6 coverage bands (same tones as Bloom ramp). */
export const COVERAGE_TONE_LABEL_ZH: Record<BloomColorTone, string> = {
  none: "0%",
  recall: "1–25%",
  understand: "26–50%",
  apply: "51–75%",
  analyze: "76–100%",
};

export interface TopicTarget {
  l2_id: string;
  target_bloom_level: BloomLevel;
  target_l4_ids: string[];
}

export interface SubjectTargetProfile {
  subject: string;
  topic_targets: TopicTarget[];
}

/** LearningGoal fields for portrait (DOMAIN_MODEL §2.2). */
export interface LearningGoal {
  goal_id: string;
  student_id: string;
  title: string;
  success_criteria: string;
  deadline: string | null;
  domain_ids: string[];
  time_policy_ref: string | null;
  target_school: string;
  /** Stored for parent view later; student UI must not show score gap. */
  reference_cutoff: number | null;
  subject_target_profiles: SubjectTargetProfile[];
}

/**
 * Per-L4 cell: verified highest Bloom from mastery_competency vector
 * (highest bloom_level with value ≥ verified threshold). Not a single mastery scalar.
 */
export interface GoalPortraitL4Cell {
  knowledge_point_id: string;
  name: string;
  verified_highest_bloom: BloomLevel | null;
  target_bloom_level: BloomLevel;
  lit: boolean;
}

/** Drill-down row for an expanded L2 (Phase 1: ALG-QUAD only). */
export interface GoalPortraitTopicRow {
  l2_id: string;
  name: string;
  lit_count: number;
  total_count: number;
  cells: GoalPortraitL4Cell[];
}

export interface GoalPortraitWeekTrend {
  week_label: string;
  /** Count of newly lit L4 cells — not a score delta. */
  newly_lit_count: number;
}

/** L2 tile on panorama layer (TP-00D). */
export type GoalPortraitL4Status = "pending" | "expanded";

export interface GoalPortraitL2Tile {
  l2_id: string;
  name: string;
  l4_status: GoalPortraitL4Status;
  lit_count: number;
  total_count: number;
  /** pending → none (灰=待展开); expanded → summary of verified blooms. */
  summary_tone: BloomColorTone;
}

/** L1 domain block on panorama (authoritative IDs from math KG §1). */
export interface GoalPortraitL1Domain {
  l1_id: string;
  name: string;
  topics: GoalPortraitL2Tile[];
}

export interface GoalPortraitView {
  goal: LearningGoal;
  /** Full-subject panorama: all L1 → L2 from sz_junior_math KG. */
  panorama: GoalPortraitL1Domain[];
  /** Drill-down L4 mosaics; only expanded L2s appear here. */
  topics: GoalPortraitTopicRow[];
  week_trends: GoalPortraitWeekTrend[];
  /** When true, UI softens to「本周前进方向」(anxiety over threshold). */
  anxiety_softened: boolean;
  anxiety_threshold: number;
  /** Copy for other subjects placeholder (student-facing Chinese). */
  other_subjects_note: string;
  /** Parent-only score table; student UI must not render gaps. */
  parent_score_config?: ParentGoalScoreConfig;
}
