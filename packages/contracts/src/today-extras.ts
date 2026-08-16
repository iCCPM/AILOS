/**
 * Parent-only score targets + student-safe today extras (TP-00E).
 * Student UI must not render score gaps (PRODUCT_MODEL §7a / §7b).
 */

export interface SubjectScoreTarget {
  subject: string;
  subject_label_zh: string;
  target_score: number;
  full_score: number;
}

/** Parent configuration layer — not rendered in student views. */
export interface ParentGoalScoreConfig {
  target_school: string;
  total_target: number;
  total_full: number;
  subject_targets: SubjectScoreTarget[];
}

export interface DailyQuote {
  id: string;
  text: string;
}

export interface TodayTaskProgress {
  completed: number;
  total: number;
  /** Explicit copy: execution fact, not mastery. */
  disclaimer_zh: string;
}

export interface WeeklyLearningSummary {
  newly_lit_skills: number;
  mistakes_closed: number;
  next_week_direction_zh: string;
}

export interface TodayExtrasQuery {
  daily_quotes: DailyQuote[];
  task_progress: TodayTaskProgress;
  weekly_summary: WeeklyLearningSummary;
}
