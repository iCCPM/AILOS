/**
 * Goal portrait / Bloom tone — PRODUCT_MODEL §7b + DOMAIN_MODEL LearningGoal.
 * Not alternate mastery_percent columns.
 */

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

/** Per-L4 cell: verified highest Bloom from KP×Skill evidence. */
export interface GoalPortraitL4Cell {
  knowledge_point_id: string;
  name: string;
  verified_highest_bloom: BloomLevel | null;
  target_bloom_level: BloomLevel;
  lit: boolean;
}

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

export interface GoalPortraitView {
  goal: LearningGoal;
  topics: GoalPortraitTopicRow[];
  week_trends: GoalPortraitWeekTrend[];
  /** When true, UI softens to「本周前进方向」(anxiety over threshold). */
  anxiety_softened: boolean;
  anxiety_threshold: number;
}
