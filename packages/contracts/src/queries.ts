/**
 * Page-level Query contracts. Backend TPs must implement these shapes
 * and replace apps/web mocks (see TP-00B page → TP table).
 */

import type {
  ClassScheduleSyncPlaceholder,
  EmotionState,
  ExamSchedule,
  HomeworkItem,
  HomeworkQueueEntry,
  KnowledgeEdge,
  KnowledgePoint,
  KnowledgePointSkill,
  LearningEvent,
  MasteryCompetency,
  MasteryState,
  Mistake,
  ModelProfile,
  ModelRoute,
  NextActionDecision,
  PlanningPolicy,
  SchoolCalendar,
  SchoolPrioritySummary,
  Skill,
  StudentProfile,
  StudentTimeBudget,
  TwinState,
  SiteSource,
  CrawlPolicy,
  CrawlIdleWindow,
  CrawlFetchLog,
  DiscoveredSiteCandidate,
} from "./schema.js";
import type { GoalPortraitView } from "./goal-portrait.js";
import type { TodayExtrasQuery } from "./today-extras.js";

export interface TodayViewQuery {
  student_profile: StudentProfile;
  twin_state: TwinState;
  emotion_state: EmotionState;
  next_action: NextActionDecision | null;
  today_extras: TodayExtrasQuery;
  /** TP-41 — real active Goal; null means Next Action = 设定目标. */
  active_goal?: {
    goal_id: string;
    state: string;
    title: string;
    domain_ids: string[];
  } | null;
  /** TP-41 — published item currently in flight (no answer key). */
  current_attempt?: CurrentAttemptView | null;
  last_feedback?: LastAttemptFeedbackView | null;
}

/** TP-41 — student-facing item; never includes answer_key. */
export interface CurrentAttemptView {
  assessment_id: string;
  item_id: string;
  question_id: string;
  stem: string;
  kind: string;
  options: Record<string, string> | null;
  knowledge_point_ids: string[];
  grain: string;
  plan_item_id: string | null;
}

export interface LastAttemptFeedbackView {
  assessment_id: string;
  correct: boolean;
  evidence_id: string | null;
  evidence_status: string | null;
  mastery_updated: boolean;
  grain: string;
  l2_fallback: boolean;
  plan_adapted: boolean;
  adaptation_audit: string;
  mistake_id: string | null;
  mistake_state: string | null;
}

export interface KnowledgeMapQuery {
  student_profile: StudentProfile;
  knowledge_points: KnowledgePoint[];
  knowledge_edges: KnowledgeEdge[];
  /** TP-05: reusable Bloom / subject skills (matrix dimension). */
  skills: Skill[];
  /** TP-05: KP×Skill links — not a Bloom subtree under KnowledgePoint. */
  knowledge_point_skills: KnowledgePointSkill[];
  mastery_states: MasteryState[];
  /** TP-05: per-(student, KP, bloom) vector; source for verified_highest_bloom. */
  mastery_competencies: MasteryCompetency[];
  /** L4 bloom tones shared with Twin goal portrait (TP-00C/00D); derived from competency. */
  goal_portrait: GoalPortraitView;
}

export interface MistakeBookQuery {
  student_profile: StudentProfile;
  mistakes: Mistake[];
}

export interface TwinPanelQuery {
  student_profile: StudentProfile;
  twin_state: TwinState;
  emotion_state: EmotionState;
  mastery_states: MasteryState[];
  /** TP-05 Bloom vector — same shape as KnowledgeMapQuery.mastery_competencies. */
  mastery_competencies: MasteryCompetency[];
  goal_portrait: GoalPortraitView;
}

export interface CompanionChatQuery {
  student_profile: StudentProfile;
  /** AIInteractionCreated (and related) events; envelope keys = learning_event. */
  interactions: LearningEvent[];
}

/** TP-21/26 Content Engine — site registry + crawl_policy + idle windows (采集控制台). */
export interface ContentSourcesQuery {
  site_sources: SiteSource[];
  crawl_policy: CrawlPolicy;
  idle_windows: CrawlIdleWindow[];
}

/**
 * TP-26 Content progress — aggregates from content_item + crawl_fetch_log
 * (DATABASE_SCHEMA §4 / §4b field names; no invented column aliases).
 */
export interface ContentProgressQuery {
  /** site_source row count */
  site_source_count: number;
  /** content_item row count (pinned key metric) */
  item_count: number;
  /** content_item.pipeline_status → count */
  by_pipeline_status: Record<string, number>;
  /**
   * Item kind (题型) derived from parsed.spec.kind after Parsing
   * (multiple_choice / open / unknown when not yet parsed).
   */
  by_item_kind: Record<string, number>;
  /** content_item.subject → count */
  by_subject: Record<string, number>;
  /** Near-N crawl_fetch_log rows, newest first */
  recent_fetch_logs: CrawlFetchLog[];
}

/** TP-26 discovery buffer — candidates are not site_source until Confirm. */
export interface SiteDiscoveryQuery {
  candidates: DiscoveredSiteCandidate[];
  /** Active search provider id (CI: stub). */
  provider: string;
}

/**
 * TP-27 asyncio crawl loop status — console-visible; not Evidence / not mastery.
 */
export interface CrawlSchedulerStatus {
  enabled: boolean;
  last_started_at: string | null;
  last_finished_at: string | null;
  /** idle | running | ok | skipped_idle | skipped_policy | error */
  last_status: string;
  last_fetch_count: number;
  last_ingest_count: number;
  last_error: string | null;
  tick_seconds: number;
}

export interface CrawlSchedulerQuery {
  scheduler: CrawlSchedulerStatus;
}

/** TP-24 EmotionState read — field names match DATABASE_SCHEMA §8 / EmotionState. */
export interface EmotionStateQuery {
  emotion_state: EmotionState;
}

/**
 * TP-23 School Context — calendar + exam_schedule + homework + planning priority.
 * Official class_schedule sync remains architecture_placeholder.
 */
export interface SchoolContextQuery {
  student_profile: StudentProfile;
  school_calendar: SchoolCalendar;
  exam_schedules: ExamSchedule[];
  homework_items: HomeworkItem[];
  homework_queue: HomeworkQueueEntry[];
  planning_priority: SchoolPrioritySummary;
  class_schedule_sync: ClassScheduleSyncPlaceholder;
}

/**
 * TP-28/32 Settings Center — profiles / AI routes / crawl / student / planning.
 * Config is infrastructure (no domain events / no Evidence).
 */
export interface AppSettingsQuery {
  model_profiles: ModelProfile[];
  model_routes: ModelRoute[];
  crawl_policy: CrawlPolicy;
  idle_windows: CrawlIdleWindow[];
  fetcher_mode: "stub" | "httpx";
  student_profile: StudentProfile;
  time_budget: StudentTimeBudget;
  planning_policy: PlanningPolicy;
}

/** TP-36 — enum option for student_profile locked selects. */
export interface StudentProfileEnumOption {
  /** English enum / pack id stored in DB. */
  value: string;
  /** Chinese display name (web may also map via labels.ts). */
  label: string;
}

/**
 * TP-36 StudentProfileOptionsQuery — locked options for settings 学生档案.
 * Values are domain enums; labels are Chinese for UI.
 */
export interface StudentProfileOptionsQuery {
  subjects: StudentProfileEnumOption[];
  target_exams: StudentProfileEnumOption[];
  stages: StudentProfileEnumOption[];
  content_packs: StudentProfileEnumOption[];
}

/** Settings「题库」— per-question attempt rollup (QuestionAttempt fields). */
export interface QuestionAttemptSummary {
  attempt_count: number;
  correct_count: number;
  incorrect_count: number;
  last_elapsed_ms: number | null;
  avg_elapsed_ms: number | null;
  last_is_correct: boolean | null;
  last_response: string | null;
  last_hint_level: number | null;
}

/**
 * Settings「题库」row — content_item + optional published question + KP chain.
 * inventory_status: pending=待入库 / published=已入库 / rejected=已拒绝.
 */
export interface QuestionBankItem {
  content_item_id: string;
  question_id: string | null;
  inventory_status: string;
  pipeline_status: string;
  subject: string;
  source_layer: string;
  source_url: string | null;
  item_kind: string;
  difficulty_est: number | null;
  difficulty_band: string;
  competency: string | null;
  stem: string;
  options: Record<string, string> | null;
  answer: string | null;
  explanation: string | null;
  l1_id: string | null;
  l1_name: string | null;
  l2_id: string | null;
  l2_name: string | null;
  l3_id: string | null;
  l3_name: string | null;
  l4_id: string | null;
  l4_name: string | null;
  incomplete_tag: boolean;
  quality_reviewed: boolean;
  created_at: string;
  collected_at: string | null;
  attempt_summary: QuestionAttemptSummary;
}

export interface QuestionBankKpOption {
  id: string;
  name: string;
}

export interface QuestionBankFacets {
  inventory_status: Record<string, number>;
  item_kind: Record<string, number>;
  source_layer: Record<string, number>;
  difficulty_band: Record<string, number>;
  l2_id: Record<string, number>;
  knowledge_points: {
    l1: QuestionBankKpOption[];
    l2: QuestionBankKpOption[];
    l3: QuestionBankKpOption[];
    l4: QuestionBankKpOption[];
  };
}

/** Settings「题库」Query — browse/filter published + pipeline content_item. */
export interface QuestionBankQuery {
  total: number;
  limit: number;
  offset: number;
  items: QuestionBankItem[];
  facets: QuestionBankFacets;
}

/** Data-source annotation required on every page. */
export interface PageDataSource {
  mode: "mock" | "api";
  pending_tps: string[];
}
