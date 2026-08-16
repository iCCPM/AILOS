/**
 * Page-level Query contracts. Backend TPs must implement these shapes
 * and replace apps/web mocks (see TP-00B page → TP table).
 */

import type {
  EmotionState,
  KnowledgeEdge,
  KnowledgePoint,
  KnowledgePointSkill,
  LearningEvent,
  MasteryCompetency,
  MasteryState,
  Mistake,
  NextActionDecision,
  Skill,
  StudentProfile,
  TwinState,
  SiteSource,
  CrawlPolicy,
  CrawlIdleWindow,
} from "./schema.js";
import type { GoalPortraitView } from "./goal-portrait.js";
import type { TodayExtrasQuery } from "./today-extras.js";

export interface TodayViewQuery {
  student_profile: StudentProfile;
  twin_state: TwinState;
  emotion_state: EmotionState;
  next_action: NextActionDecision | null;
  today_extras: TodayExtrasQuery;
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

/** TP-21 Content Engine admin reads — no dedicated web page in Phase 1. */
export interface ContentSourcesQuery {
  site_sources: SiteSource[];
  crawl_policy: CrawlPolicy;
  idle_windows: CrawlIdleWindow[];
}

/** TP-24 EmotionState read — field names match DATABASE_SCHEMA §8 / EmotionState. */
export interface EmotionStateQuery {
  emotion_state: EmotionState;
}

/** Data-source annotation required on every page. */
export interface PageDataSource {
  mode: "mock" | "api";
  pending_tps: string[];
}
