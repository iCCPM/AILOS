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
  /** TP-34 — enable browser-use smart extract for this source. */
  smart_extract?: boolean;
}

/** TP-34 — toggle smart extract on an existing site source. */
export interface UpdateSiteSourceSmartExtractCommand {
  command_type: "UpdateSiteSourceSmartExtract";
  site_source_id: string;
  smart_extract: boolean;
}

/** TP-34 — run browser-use extraction → IngestContentPaste-isomorphic ingest. */
export interface RunSmartExtractCommand {
  command_type: "RunSmartExtract";
  site_source_id: string;
  /** Optional ModelProfile id; default picks flash/mini-style profile. */
  profile_id?: string | null;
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

/** TP-21/28 — update crawl_policy (+ idle windows / fetcher; settings sole editor). */
export interface UpdateCrawlPolicyCommand {
  command_type: "UpdateCrawlPolicy";
  max_concurrent?: number;
  request_interval_seconds?: number;
  max_urls_per_run?: number;
  enabled?: boolean;
  /** Optional idle windows replace; omit to leave unchanged. */
  idle_windows?: Array<{ start: string; end: string; label?: string | null }>;
  /** Optional fetcher mode: stub | httpx. */
  fetcher_mode?: "stub" | "httpx";
}

/**
 * TP-32 — role × capability → profile_ref (infra, not Evidence).
 * Endpoint / key live on ModelProfile; routes only select a profile.
 */
export interface UpdateModelRouteCommand {
  command_type: "UpdateModelRoute";
  role: string;
  /** Null/omit = dialogue-only route key. */
  capability?: string | null;
  /** References ModelProfile.profile_id. */
  profile_ref: string;
}

/** TP-32 — create/update a reusable LLM profile (key stored via api_key_ref). */
export interface UpsertModelProfileCommand {
  command_type: "UpsertModelProfile";
  /** Omit / null = create with generated id. */
  profile_id?: string | null;
  display_name: string;
  provider: string;
  model_id: string;
  endpoint?: string | null;
  /** Raw API key; empty/omit keeps existing secret. Never echoed / never in events. */
  api_key?: string | null;
}

/** TP-32 — delete profile; refused when any route still references it. */
export interface DeleteModelProfileCommand {
  command_type: "DeleteModelProfile";
  profile_id: string;
}

/** TP-28 — student_profile enablement (Amendment 002 A1); optional time budget. */
export interface UpdateStudentProfileCommand {
  command_type: "UpdateStudentProfile";
  student_id: string;
  enabled_subjects?: string[];
  target_exam?: string;
  stage?: string;
  content_packs_enabled?: string[];
  /** Weekly available minutes — TimeProfile VO; not a new subject gate. */
  weekly_budget_minutes?: number;
}

/** TP-28 — planning school-priority windows (infra config, not domain events). */
export interface UpdatePlanningPolicyCommand {
  command_type: "UpdatePlanningPolicy";
  exam_priority_hours?: number;
  homework_due_hours?: number;
}

/**
 * TP-32 — connection test for a model profile (stub mode in CI; live when configured).
 * Replaces route-scoped TestModelRoute for the settings UX.
 */
export interface TestModelProfileCommand {
  command_type: "TestModelProfile";
  profile_id: string;
}

/**
 * TP-32 UX — list model ids from OpenAI-compatible ``GET /v1/models``.
 * Prefer ``api_key`` from the form; if omitted, reuse secret via ``profile_id``.
 */
export interface ListProviderModelsCommand {
  command_type: "ListProviderModels";
  endpoint: string;
  /** Optional vendor hint (stub skips live dial). */
  provider?: string | null;
  /** Raw key for the request; omit when reusing a saved profile key. */
  api_key?: string | null;
  /** When api_key omitted, resolve secret from this saved profile. */
  profile_id?: string | null;
}

/** @deprecated TP-32 — prefer TestModelProfile; kept for route→profile resolution. */
export interface TestModelRouteCommand {
  command_type: "TestModelRoute";
  role: string;
  capability?: string | null;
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

/**
 * TP-30 — operator manual crawl round (skips idle window; still crawl_policy + robots).
 * Response payload is CrawlRunSummary.
 */
export interface TriggerCrawlOnceCommand {
  command_type: "TriggerCrawlOnce";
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

/** TP-41 — create Draft Goal and activate (enabled_subjects gate). */
export interface CreateAndActivateGoalCommand {
  command_type: "CreateAndActivateGoal";
  student_id: string;
  title?: string;
  domain_ids?: string[];
  success_criteria?: string | Record<string, unknown>;
}

/** TP-41 — submit the current Next Action item; idempotent per assessment_id. */
export interface SubmitNextActionAnswerCommand {
  command_type: "SubmitNextActionAnswer";
  student_id: string;
  assessment_id: string;
  item_id: string;
  response: string;
  hint_level?: number;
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
  | UpdateSiteSourceSmartExtractCommand
  | RunSmartExtractCommand
  | UpdateCrawlPolicyCommand
  | UpdateModelRouteCommand
  | UpsertModelProfileCommand
  | DeleteModelProfileCommand
  | UpdateStudentProfileCommand
  | UpdatePlanningPolicyCommand
  | TestModelProfileCommand
  | ListProviderModelsCommand
  | TestModelRouteCommand
  | DiscoverSiteSourcesCommand
  | ConfirmDiscoveredSiteSourceCommand
  | SetCrawlSchedulerEnabledCommand
  | TriggerCrawlOnceCommand
  | ApplyEmotionBehaviorCommand
  | CommitEmotionProposalCommand
  | CaptureMistakePhotoCommand
  | ScheduleExamCommand
  | CaptureHomeworkCommand
  | CreateAndActivateGoalCommand
  | SubmitNextActionAnswerCommand;
