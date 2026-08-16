import type {
  CompanionChatQuery,
  GoalPortraitView,
  KnowledgeMapQuery,
  MistakeBookQuery,
  TodayViewQuery,
  TwinPanelQuery,
} from "@ailos/contracts";
import companionEvents from "./companion_events.json";
import emotionState from "./emotion_state.json";
import goalPortraitRaw from "./goal_portrait.json";
import knowledgeEdges from "./knowledge_edges.json";
import knowledgePoints from "./knowledge_points.json";
import masteryStates from "./mastery_states.json";
import mistakes from "./mistakes.json";
import studentProfile from "./student_profile.json";
import twinState from "./twin_state.json";

const goalPortraitFixture = goalPortraitRaw as unknown as {
  anxiety_threshold: number;
  goal: GoalPortraitView["goal"];
  panorama: GoalPortraitView["panorama"];
  topics: GoalPortraitView["topics"];
  week_trends: GoalPortraitView["week_trends"];
  other_subjects_note: string;
};

function buildGoalPortrait(): GoalPortraitView {
  const anxiety = emotionState.anxiety;
  const threshold = goalPortraitFixture.anxiety_threshold;
  return {
    goal: goalPortraitFixture.goal,
    panorama: goalPortraitFixture.panorama,
    topics: goalPortraitFixture.topics,
    week_trends: goalPortraitFixture.week_trends,
    anxiety_threshold: threshold,
    anxiety_softened: anxiety > threshold,
    other_subjects_note: goalPortraitFixture.other_subjects_note,
  };
}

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
    goal_portrait: buildGoalPortrait(),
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
    goal_portrait: buildGoalPortrait(),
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
  goalPortraitRaw,
  knowledgeEdges,
  knowledgePoints,
  masteryStates,
  mistakes,
  studentProfile,
  twinState,
};
