import type {
  CompanionChatQuery,
  KnowledgeMapQuery,
  MistakeBookQuery,
  TodayViewQuery,
  TwinPanelQuery,
} from "@ailos/contracts";
import companionEvents from "./companion_events.json";
import emotionState from "./emotion_state.json";
import knowledgeEdges from "./knowledge_edges.json";
import knowledgePoints from "./knowledge_points.json";
import masteryStates from "./mastery_states.json";
import mistakes from "./mistakes.json";
import studentProfile from "./student_profile.json";
import twinState from "./twin_state.json";

export function loadTodayView(): TodayViewQuery {
  return {
    student_profile: studentProfile,
    twin_state: twinState,
    emotion_state: emotionState,
    next_action: twinState.payload.decision,
  };
}

export function loadKnowledgeMap(): KnowledgeMapQuery {
  return {
    student_profile: studentProfile,
    knowledge_points: knowledgePoints,
    knowledge_edges: knowledgeEdges,
    mastery_states: masteryStates,
  };
}

export function loadMistakeBook(): MistakeBookQuery {
  return {
    student_profile: studentProfile,
    mistakes,
  };
}

export function loadTwinPanel(): TwinPanelQuery {
  return {
    student_profile: studentProfile,
    twin_state: twinState,
    emotion_state: emotionState,
    mastery_states: masteryStates,
  };
}

export function loadCompanionChat(): CompanionChatQuery {
  return {
    student_profile: studentProfile,
    interactions: companionEvents,
  };
}

export {
  companionEvents,
  emotionState,
  knowledgeEdges,
  knowledgePoints,
  masteryStates,
  mistakes,
  studentProfile,
  twinState,
};
