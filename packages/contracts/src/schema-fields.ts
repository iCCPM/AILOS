/**
 * Required / documented columns from docs/AILOS_DATABASE_SCHEMA.md.
 * Used by static mock-key checks (TP-00B Tests).
 */

export const STUDENT_PROFILE_FIELDS = [
  "student_id",
  "enabled_subjects",
  "target_exam",
  "stage",
  "content_packs_enabled",
] as const;

export const KNOWLEDGE_POINT_FIELDS = [
  "id",
  "subject",
  "stage",
  "level",
  "parent_id",
  "name",
  "description",
  "grade",
  "difficulty",
  "importance",
  "estimated_learning_time_min",
  "exam_weight",
  "content_pack",
  "status",
  "bnup_ref",
  "curriculum_ref",
] as const;

export const KNOWLEDGE_EDGE_FIELDS = ["from_id", "to_id", "type"] as const;

/** §3 skill */
export const SKILL_FIELDS = [
  "skill_id",
  "bloom_level",
  "description",
  "subject",
] as const;

/** §3 knowledge_point_skill matrix */
export const KNOWLEDGE_POINT_SKILL_FIELDS = [
  "knowledge_point_id",
  "skill_id",
] as const;

/** §5 mastery_competency Bloom vector (not a single mastery column). */
export const MASTERY_COMPETENCY_FIELDS = [
  "student_id",
  "knowledge_point_id",
  "bloom_level",
  "value",
] as const;

export const MISTAKE_FIELDS = [
  "id",
  "student_id",
  "source_attempt_id",
  "image_ref",
  "ocr_text",
  "error_type",
  "root_family",
  "kp_ids",
  "state",
  "pattern_id",
  "last_event_id",
] as const;

export const TWIN_STATE_FIELDS = [
  "twin_version",
  "student_id",
  "goal_id",
  "drum_constraint_id",
  "taken_at",
  "payload",
  "rebuilt_from_event_id",
] as const;

export const EMOTION_STATE_FIELDS = [
  "student_id",
  "confidence",
  "frustration",
  "anxiety",
  "boredom",
  "engagement",
  "source",
  "ai_proposal",
  "updated_at",
  "last_event_id",
] as const;

export const MASTERY_STATE_FIELDS = [
  "student_id",
  "knowledge_point_id",
  "p_know",
  "p_init",
  "p_learn",
  "p_slip",
  "p_guess",
  "retrievability",
  "stability_days",
  "difficulty",
  "fsrs_due_at",
  "last_rating",
  "transfer_readiness",
  "confidence_of_estimate",
  "grain",
  "algorithm_bkt",
  "algorithm_fsrs",
  "updated_at",
  "last_event_id",
  "display_mastery",
  "observation_count",
  "blend_formula_version",
  "evidence_insufficient",
] as const;

/** TP-10 L2 rollup read view fields (not BKT write columns). */
export const MASTERY_L2_ROLLUP_FIELDS = [
  "student_id",
  "knowledge_point_id",
  "display_mastery",
  "observation_count",
  "evidence_insufficient",
  "blend_formula_version",
  "rollup_method",
  "leaf_knowledge_point_ids",
] as const;

export const LEARNING_EVENT_FIELDS = [
  "event_id",
  "event_type",
  "occurred_at",
  "student_id",
  "session_id",
  "task_id",
  "producer_context",
  "schema_version",
  "payload",
  "content_refs",
  "causation_id",
  "correlation_id",
] as const;

/** Forbidden gamification / false-mastery columns (T-GM1 + schema bans). */
export const FORBIDDEN_SCHEMA_KEYS = [
  "points",
  "badge",
  "badges",
  "checkin",
  "check_in",
  "check-in",
  "mastery_percent",
  "gamification",
] as const;
