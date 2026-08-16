/**
 * Schema entity types — column names must match docs/AILOS_DATABASE_SCHEMA.md verbatim.
 * Authority: AILOS_DATABASE_SCHEMA.md
 */

/** §9 Student Profile（配置） */
export interface StudentProfile {
  student_id: string;
  enabled_subjects: string[];
  target_exam: string;
  stage: string;
  content_packs_enabled: string[];
}

/** §2 KnowledgePoint（L1–L4） */
export interface KnowledgePoint {
  id: string;
  subject: string;
  stage: string;
  level: number;
  parent_id: string | null;
  name: string;
  description: string;
  grade: string;
  difficulty: number;
  importance: number;
  estimated_learning_time_min: number;
  exam_weight: number | null;
  content_pack: string | null;
  status: string;
  bnup_ref: Record<string, unknown> | null;
  curriculum_ref: string | null;
}

/** §2 knowledge_edge */
export interface KnowledgeEdge {
  from_id: string;
  to_id: string;
  type: string;
}

/** §3 skill — Bloom / subject ability; independent of KnowledgePoint tree. */
export interface Skill {
  skill_id: string;
  bloom_level: string;
  description: string;
  subject: string | null;
}

/** §3 knowledge_point_skill — matrix PK (knowledge_point_id, skill_id). */
export interface KnowledgePointSkill {
  knowledge_point_id: string;
  skill_id: string;
}

/**
 * §5 mastery_competency — Bloom vector cell.
 * Forbidden: collapsing into a single mastery / mastery_percent column.
 */
export interface MasteryCompetency {
  student_id: string;
  knowledge_point_id: string;
  bloom_level: string;
  value: number;
}

/** §7 Mistake */
export interface Mistake {
  id: string;
  student_id: string;
  source_attempt_id: string | null;
  image_ref: string | null;
  ocr_text: string | null;
  error_type: string | null;
  root_family: string | null;
  kp_ids: string[] | null;
  state: string;
  pattern_id: string | null;
  last_event_id: string;
}

/** §8 twin_state */
export interface TwinState {
  twin_version: string;
  student_id: string;
  goal_id: string | null;
  drum_constraint_id: string | null;
  taken_at: string;
  payload: TwinPayload;
  rebuilt_from_event_id: string;
}

/**
 * twin_state.payload — schema marks this as jsonb「各层只读摘要」。
 * Nested keys for Constraint / Buffer follow CONSTRAINT_MODEL / BUFFER_MODEL;
 * they are not alternate mastery columns.
 */
export interface TwinPayload {
  constraint: ConstraintInstanceSummary | null;
  buffers: LearningBufferSummary[];
  decision: NextActionDecision | null;
}

/** Derived ConstraintInstance fields (CONSTRAINT_MODEL §5); shown via twin payload. */
export interface ConstraintInstanceSummary {
  constraint_id: string;
  student_id: string;
  goal_id: string | null;
  type: string;
  target_ref: string;
  impact: number;
  urgency: number;
  risk: number;
  goal_dependency: number;
  score: number;
  is_drum: boolean;
  calculated_at: string;
  twin_version: string;
  algorithm_version: string;
}

/** Buffer read-model keys aligned with LEARNING_BUFFER_MODEL. */
export interface LearningBufferSummary {
  buffer_type: string;
  consumption_ratio: number;
  color: string;
  planned_mastery: number;
  actual_mastery: number;
}

/** Decision Layer Next Action — LearningTask core fields from DOMAIN_MODEL §2.8. */
export interface NextActionDecision {
  type: string;
  knowledge_point_ids: string[];
  estimated_minutes: number;
  plan_item_id: string | null;
  title: string;
  rationale: string;
}

/** §8 emotion_state */
export interface EmotionState {
  student_id: string;
  confidence: number;
  frustration: number;
  anxiety: number;
  boredom: number;
  engagement: number;
  source: string;
  ai_proposal: Record<string, unknown> | null;
  updated_at: string;
  last_event_id: string;
}

/** §5 mastery_state (display aid for Twin / map; not completion rate).
 * TP-10 adds read-model overlays: display_mastery / observation_count /
 * blend_formula_version / evidence_insufficient.
 * Forbidden: mastery_percent; never treat display_mastery as BKT/FSRS truth.
 */
export interface MasteryState {
  student_id: string;
  knowledge_point_id: string;
  p_know: number;
  p_init: number;
  p_learn: number;
  p_slip: number;
  p_guess: number;
  retrievability: number;
  stability_days: number;
  difficulty: number;
  fsrs_due_at: string | null;
  last_rating: number | null;
  transfer_readiness: number;
  confidence_of_estimate: number;
  grain: string;
  algorithm_bkt: string;
  algorithm_fsrs: string;
  updated_at: string;
  last_event_id: string;
  /** OD-MASTERY-BLEND display scalar — not storage truth. */
  display_mastery: number;
  /** Evidence / BKT observation count — must be shown with continuous values. */
  observation_count: number;
  /** e.g. mastery-blend:v1 — must match Snapshot metadata. */
  blend_formula_version: string;
  /** True when observation_count below versioned sample floor. */
  evidence_insufficient: boolean;
}

/**
 * TP-10 L2 rollup read view — mean of leaf display_mastery; not steppable BKT state.
 */
export interface MasteryL2RollupView {
  student_id: string;
  knowledge_point_id: string;
  display_mastery: number;
  observation_count: number;
  evidence_insufficient: boolean;
  blend_formula_version: string;
  rollup_method: string;
  leaf_knowledge_point_ids: string[];
}

/** §1 learning_event envelope */
export interface LearningEvent {
  event_id: string;
  event_type: string;
  occurred_at: string;
  student_id: string;
  session_id: string | null;
  task_id: string | null;
  producer_context: string;
  schema_version: string;
  payload: Record<string, unknown>;
  content_refs: Record<string, unknown> | null;
  causation_id: string | null;
  correlation_id: string | null;
}

/** §4b site_source — Content Engine crawl origin registry (TP-21/34). */
export interface SiteSource {
  id: string;
  name: string;
  base_url: string;
  enabled: boolean;
  created_at: string;
  notes: string | null;
  /** TP-34 — browser-use intelligent extraction (default off). */
  smart_extract?: boolean;
}

/** §4b crawl_policy — engineering throttle (Amendment 003). */
export interface CrawlPolicy {
  max_concurrent: number;
  request_interval_seconds: number;
  max_urls_per_run: number;
  enabled: boolean;
}

/** §4b crawl_idle_window */
export interface CrawlIdleWindow {
  start: string;
  end: string;
  label: string | null;
}

/** §4b crawl_fetch_log — per-URL crawl attempt (TP-21/26/30 progress timeline). */
export interface CrawlFetchLog {
  id: string;
  site_source_id: string;
  url: string;
  started_at: string;
  finished_at: string;
  status: string;
  detail: string | null;
  content_item_id: string | null;
  /** TP-30: manual operator trigger vs auto scheduler. */
  trigger_source: "manual" | "auto";
}

/** TP-30 — summary returned by TriggerCrawlOnce. */
export interface CrawlRunSummary {
  trigger_source: "manual" | "auto";
  status: string;
  fetch_count: number;
  ingest_count: number;
  error_count: number;
  errors: Array<{ url: string; detail: string | null; status: string }>;
  started_at: string | null;
  finished_at: string | null;
}

/** TP-26 discovery candidate — not in site_source registry until confirmed. */
export interface DiscoveredSiteCandidate {
  id: string;
  name: string;
  base_url: string;
  snippet: string | null;
  discovered_at: string;
}

/** §4 content_item (pipeline object; published projection is question). */
export interface ContentItem {
  id: string;
  source_layer: string;
  source_url: string | null;
  collected_at: string | null;
  pipeline_status: string;
  fingerprint: string;
  l2_id: string | null;
  l4_id: string | null;
  incomplete_tag: boolean;
  subject: string;
  difficulty_est: number | null;
  quality_reviewer: string | null;
  created_at: string;
}

/** §10 / SCHOOL_CONTEXT — calendar day entry inside SchoolCalendar.days[]. */
export interface SchoolCalendarDay {
  date: string;
  kind: string;
  label: string | null;
}

/** §10 school_calendar — SCHOOL_CONTEXT SchoolCalendar. */
export interface SchoolCalendar {
  year: number;
  region: string;
  days: SchoolCalendarDay[];
}

/** §10 exam_schedule — SCHOOL_CONTEXT ExamSchedule. */
export interface ExamSchedule {
  id: string;
  student_id: string;
  exam_type: string;
  at: string;
  subjects: string[];
  weight: number;
}

/** §10 homework_item — SCHOOL_CONTEXT HomeworkItem (+ queue join fields). */
export interface HomeworkItem {
  id: string;
  student_id: string;
  content_item_id: string | null;
  photo_refs: string[];
  parsed: boolean;
  due_at: string;
  subject: string;
  source_ref: string | null;
  status: string;
}

/**
 * §10 HomeworkQueue read row — SCHOOL_CONTEXT HomeworkQueue.
 * `source_ref` points at homework_item.id when captured via photo.
 */
export interface HomeworkQueueEntry {
  due_at: string;
  subject: string;
  source_ref: string;
  status: string;
}

/**
 * Official ClassSchedule sync — architecture placeholder only (TP-23).
 * No sync logic in P1.
 */
export interface ClassScheduleSyncPlaceholder {
  status: "architecture_placeholder";
  message: string;
}

/** Planning school-priority summary (SCHOOL_CONTEXT §3). */
export interface SchoolPrioritySummary {
  exam_within_48h: boolean;
  nearest_exam_id: string | null;
  /** TP-29/28: due or within configured homework_due_hours (default 24). */
  homework_due_or_imminent: boolean;
  nearest_homework_id: string | null;
  suppress_unrelated_new_lessons: boolean;
  priority_rank_note: string;
}

/**
 * TP-32 — reusable LLM profile (configured once; routes select by profile_ref).
 * API key stored via api_key_ref only; query returns masked preview.
 */
export interface ModelProfile {
  profile_id: string;
  display_name: string;
  provider: string;
  endpoint: string | null;
  model_id: string;
  api_key_ref: string | null;
  /** Masked key preview (e.g. abcd…wxyz); never full secret. */
  api_key_masked: string | null;
}

/**
 * TP-28/32 — model route row (role × capability → profile_ref).
 * provider/model/endpoint/key are resolved from the referenced profile for display.
 */
export interface ModelRoute {
  role: string;
  capability: string | null;
  /** TP-32 — references ModelProfile.profile_id. */
  profile_ref: string | null;
  provider: string;
  model_id: string;
  endpoint: string | null;
  api_key_ref: string | null;
  /** Masked key preview (e.g. abcd…wxyz); never full secret. */
  api_key_masked: string | null;
}

/** TP-28 §4c — planning policy windows (hours). */
export interface PlanningPolicy {
  exam_priority_hours: number;
  homework_due_hours: number;
}

/** TP-28 student time budget summary (via TimeProfile; not a subject gate). */
export interface StudentTimeBudget {
  weekly_budget_minutes: number | null;
  time_policy_id: string | null;
}
