/**
 * Command stubs — Web may only propose commands (T-W1).
 * Field names align with backend handlers (TP-06 / TP-19).
 */

export interface StartNextActionCommand {
  command_type: "StartNextAction";
  student_id: string;
  plan_item_id: string | null;
}

export interface OpenMistakeCommand {
  command_type: "OpenMistake";
  student_id: string;
  mistake_id: string;
}

export interface SendCompanionMessageCommand {
  command_type: "SendCompanionMessage";
  student_id: string;
  text: string;
}

/** TP-19 Teacher — text teaching; mastery_touched always false. */
export interface RequestTeachingCommand {
  command_type: "RequestTeaching";
  student_id: string;
  topic: string;
  knowledge_point_ids: string[];
  twin_summary?: Record<string, unknown>;
}

/** TP-19 Teacher — image teaching via OCR Analysis; low confidence → Dispute. */
export interface RequestImageTeachingCommand {
  command_type: "RequestImageTeaching";
  student_id: string;
  image_ref: string;
  knowledge_point_ids?: string[];
}

/** TP-19 Examiner — bank-first select or AI Generating draft (not published). */
export interface RequestExamItemCommand {
  command_type: "RequestExamItem";
  student_id: string;
  knowledge_point_ids: string[];
  competency?: string;
  difficulty?: string;
}

/** TP-21 — register a crawl site source (no whitelist). */
export interface AddSiteSourceCommand {
  command_type: "AddSiteSource";
  name: string;
  base_url: string;
  enabled?: boolean;
  notes?: string | null;
}

/** TP-21 — remove a crawl site source. */
export interface RemoveSiteSourceCommand {
  command_type: "RemoveSiteSource";
  site_source_id: string;
}

/** TP-21 — paste URL/text fallback into content pipeline (not auto-published). */
export interface IngestContentPasteCommand {
  command_type: "IngestContentPaste";
  text: string;
  source_url?: string | null;
  source_layer?: "official" | "student" | "internet" | "ai";
}

/** TP-21 — update crawl_policy throttle (engineering, not compliance). */
export interface UpdateCrawlPolicyCommand {
  command_type: "UpdateCrawlPolicy";
  max_concurrent?: number;
  request_interval_seconds?: number;
  max_urls_per_run?: number;
  enabled?: boolean;
}

/** TP-26 — run pluggable search provider; results stay in discovery buffer only. */
export interface DiscoverSiteSourcesCommand {
  command_type: "DiscoverSiteSources";
  query: string;
  limit?: number;
}

/** TP-26 — confirm a discovery candidate into site_source registry. */
export interface ConfirmDiscoveredSiteSourceCommand {
  command_type: "ConfirmDiscoveredSiteSource";
  discovery_id: string;
  enabled?: boolean;
  notes?: string | null;
}

/** TP-27 — enable/disable in-process asyncio crawl loop (console). */
export interface SetCrawlSchedulerEnabledCommand {
  command_type: "SetCrawlSchedulerEnabled";
  enabled: boolean;
}

/** TP-24 — deterministic behavior → emotion_state (rule writer). */
export interface ApplyEmotionBehaviorCommand {
  command_type: "ApplyEmotionBehavior";
  student_id: string;
  signals: string[];
  behavior_event_ids: string[];
}

/** TP-24 — AI EmotionProposal hybrid commit; empty evidence → rejected, no dim write. */
export interface CommitEmotionProposalCommand {
  command_type: "CommitEmotionProposal";
  student_id: string;
  proposal: Record<string, unknown>;
  behavior_event_ids: string[];
}

/**
 * TP-23 — shared photo capture for mistake + homework pipeline.
 * `image_ref` is the upload id returned by POST /uploads/images.
 */
export interface CaptureMistakePhotoCommand {
  command_type: "CaptureMistakePhoto";
  student_id: string;
  image_ref: string;
  /** Optional subject context; must align with enabled_subjects when set. */
  subject?: string | null;
}

/** TP-23 — schedule a school exam (ExamScheduled → exam_schedule). */
export interface ScheduleExamCommand {
  command_type: "ScheduleExam";
  student_id: string;
  exam_type: string;
  /** ISO-8601 exam start (`ExamSchedule.at`). */
  at: string;
  subjects: string[];
  weight: number;
}

/** TP-23 — capture homework photo(s) into HomeworkItem + HomeworkQueue. */
export interface CaptureHomeworkCommand {
  command_type: "CaptureHomework";
  student_id: string;
  photo_refs: string[];
  due_at: string;
  subject: string;
  content_item_id?: string | null;
  parsed?: boolean;
  source_ref?: string | null;
}

export type AilosCommand =
  | StartNextActionCommand
  | OpenMistakeCommand
  | SendCompanionMessageCommand
  | RequestTeachingCommand
  | RequestImageTeachingCommand
  | RequestExamItemCommand
  | AddSiteSourceCommand
  | RemoveSiteSourceCommand
  | IngestContentPasteCommand
  | UpdateCrawlPolicyCommand
  | DiscoverSiteSourcesCommand
  | ConfirmDiscoveredSiteSourceCommand
  | SetCrawlSchedulerEnabledCommand
  | ApplyEmotionBehaviorCommand
  | CommitEmotionProposalCommand
  | CaptureMistakePhotoCommand
  | ScheduleExamCommand
  | CaptureHomeworkCommand;
