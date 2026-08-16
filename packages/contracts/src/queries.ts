/**
 * Page-level Query contracts. Backend TPs must implement these shapes
 * and replace apps/web mocks (see TP-00B page → TP table).
 */

import type {
  EmotionState,
  KnowledgeEdge,
  KnowledgePoint,
  LearningEvent,
  MasteryState,
  Mistake,
  NextActionDecision,
  StudentProfile,
  TwinState,
} from "./schema.js";

export interface TodayViewQuery {
  student_profile: StudentProfile;
  twin_state: TwinState;
  emotion_state: EmotionState;
  next_action: NextActionDecision | null;
}

export interface KnowledgeMapQuery {
  student_profile: StudentProfile;
  knowledge_points: KnowledgePoint[];
  knowledge_edges: KnowledgeEdge[];
  mastery_states: MasteryState[];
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
}

export interface CompanionChatQuery {
  student_profile: StudentProfile;
  /** AIInteractionCreated (and related) events; envelope keys = learning_event. */
  interactions: LearningEvent[];
}

/** Data-source annotation required on every page. */
export interface PageDataSource {
  mode: "mock";
  pending_tps: string[];
}
