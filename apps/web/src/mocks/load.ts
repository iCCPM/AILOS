import type {
  CompanionChatQuery,
  GoalPortraitView,
  KnowledgeMapQuery,
  MistakeBookQuery,
  ParentGoalScoreConfig,
  SchoolContextQuery,
  TodayExtrasQuery,
  TodayViewQuery,
  TwinPanelQuery,
} from "@ailos/contracts";
import companionEvents from "./companion_events.json";
import emotionState from "./emotion_state.json";
import examSchedules from "./exam_schedules.json";
import goalPortraitRaw from "./goal_portrait.json";
import homeworkItems from "./homework_items.json";
import knowledgeEdges from "./knowledge_edges.json";
import knowledgePointSkills from "./knowledge_point_skills.json";
import knowledgePoints from "./knowledge_points.json";
import masteryCompetencies from "./mastery_competencies.json";
import masteryStates from "./mastery_states.json";
import mistakes from "./mistakes.json";
import schoolCalendar from "./school_calendar.json";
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

export function loadSchoolContext(): SchoolContextQuery {
  const items = homeworkItems as SchoolContextQuery["homework_items"];
  return {
    student_profile: studentProfile,
    school_calendar: schoolCalendar as SchoolContextQuery["school_calendar"],
    exam_schedules: examSchedules as SchoolContextQuery["exam_schedules"],
    homework_items: items,
    homework_queue: items.map((h) => ({
      due_at: h.due_at,
      subject: h.subject,
      source_ref: h.source_ref ?? h.id,
      status: h.status,
    })),
    planning_priority: {
      exam_within_48h: false,
      nearest_exam_id: null,
      homework_due_or_imminent: false,
      nearest_homework_id: null,
      suppress_unrelated_new_lessons: false,
      priority_rank_note: "no_exam_48h_no_homework_due",
    },
    class_schedule_sync: {
      status: "architecture_placeholder",
      message: "官方课表同步仅架构占位（TP-23）；Phase 1 用手录考试日与作业拍照。",
    },
  };
}

export {
  companionEvents,
  emotionState,
  examSchedules,
  goalPortraitRaw,
  homeworkItems,
  knowledgeEdges,
  knowledgePointSkills,
  knowledgePoints,
  masteryCompetencies,
  masteryStates,
  mistakes,
  schoolCalendar,
  skills,
  studentProfile,
  todayExtras,
  twinState,
};
