import type {
  CompanionChatQuery,
  GoalPortraitView,
  KnowledgeMapQuery,
  MistakeBookQuery,
  ParentGoalScoreConfig,
  TodayExtrasQuery,
  TodayViewQuery,
  TwinPanelQuery,
} from "@ailos/contracts";
import companionEvents from "./companion_events.json";
import emotionState from "./emotion_state.json";
import goalPortraitRaw from "./goal_portrait.json";
import knowledgeEdges from "./knowledge_edges.json";
import knowledgePointSkills from "./knowledge_point_skills.json";
import knowledgePoints from "./knowledge_points.json";
import masteryCompetencies from "./mastery_competencies.json";
import masteryStates from "./mastery_states.json";
import mistakes from "./mistakes.json";
import skills from "./skills.json";
import studentProfile from "./student_profile.json";
import todayExtras from "./today_extras.json";
import twinState from "./twin_state.json";

const goalPortraitFixture = goalPortraitRaw as unknown as {
  anxiety_threshold: number;
  goal: GoalPortraitView["goal"];
  panorama: GoalPortraitView["panorama"];
  topics: GoalPortraitView["topics"];
  week_trends: GoalPortraitView["week_trends"];
  other_subjects_note: string;
  parent_score_config: ParentGoalScoreConfig;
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
    parent_score_config: goalPortraitFixture.parent_score_config,
  };
}

export function loadTodayView(): TodayViewQuery {
  return {
    student_profile: studentProfile,
    twin_state: twinState,
    emotion_state: emotionState,
    next_action: twinState.payload.decision,
    today_extras: todayExtras as TodayExtrasQuery,
  };
}

export function loadKnowledgeMap(): KnowledgeMapQuery {
  return {
    student_profile: studentProfile,
    knowledge_points: knowledgePoints,
    knowledge_edges: knowledgeEdges,
    skills,
    knowledge_point_skills: knowledgePointSkills,
    mastery_states: masteryStates,
    mastery_competencies: masteryCompetencies,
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
    mastery_competencies: masteryCompetencies,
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
  knowledgePointSkills,
  knowledgePoints,
  masteryCompetencies,
  masteryStates,
  mistakes,
  skills,
  studentProfile,
  todayExtras,
  twinState,
};
