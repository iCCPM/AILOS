/** Thin HTTP client for TP-19 companion / tutor + TP-22 mistake + TP-23 school + TP-24 emotion + TP-26 content. */

import type {
  AilosCommand,
  AppSettingsQuery,
  CompanionChatQuery,
  ContentProgressQuery,
  ContentSourcesQuery,
  CrawlSchedulerQuery,
  EmotionStateQuery,
  KnowledgeMapQuery,
  MistakeBookQuery,
  QuestionBankQuery,
  SchoolContextQuery,
  SiteDiscoveryQuery,
  StudentProfileOptionsQuery,
  TodayViewQuery,
  TwinPanelQuery,
} from "@ailos/contracts";

const API_BASE =
  (typeof import.meta !== "undefined" &&
    (import.meta as { env?: { VITE_API_BASE?: string } }).env?.VITE_API_BASE) ||
  "http://127.0.0.1:8000";

export async function queryCompanionChat(studentId: string) {
  const url = new URL("/queries/companion-chat", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`companion-chat ${res.status}`);
  return res.json() as Promise<CompanionChatQuery>;
}

export async function queryMistakeBook(studentId: string) {
  const url = new URL("/queries/mistake-book", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`mistake-book ${res.status}`);
  return res.json() as Promise<MistakeBookQuery>;
}

export async function querySchoolContext(studentId: string) {
  const url = new URL("/queries/school-context", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`school-context ${res.status}`);
  return res.json() as Promise<SchoolContextQuery>;
}

export async function queryEmotionState(studentId: string) {
  const url = new URL("/queries/emotion-state", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`emotion-state ${res.status}`);
  return res.json() as Promise<EmotionStateQuery>;
}

export async function queryTwinPanel(studentId: string) {
  const url = new URL("/queries/twin-panel", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`twin-panel ${res.status}`);
  return res.json() as Promise<TwinPanelQuery>;
}

export async function queryTodayView(studentId: string) {
  const url = new URL("/queries/today-view", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`today-view ${res.status}`);
  return res.json() as Promise<TodayViewQuery>;
}

export async function queryKnowledgeMap(studentId: string) {
  const url = new URL("/queries/knowledge-map", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`knowledge-map ${res.status}`);
  return res.json() as Promise<KnowledgeMapQuery>;
}

export async function queryContentSources() {
  const res = await fetch(new URL("/queries/content-sources", API_BASE));
  if (!res.ok) throw new Error(`content-sources ${res.status}`);
  return res.json() as Promise<ContentSourcesQuery>;
}

export async function queryContentProgress(recentN = 20) {
  const url = new URL("/queries/content-progress", API_BASE);
  url.searchParams.set("recent_n", String(recentN));
  const res = await fetch(url);
  if (!res.ok) throw new Error(`content-progress ${res.status}`);
  return res.json() as Promise<ContentProgressQuery>;
}

export type QuestionBankFilterParams = {
  inventory_status?: string;
  l1_id?: string;
  l2_id?: string;
  l3_id?: string;
  l4_id?: string;
  item_kind?: string;
  source_layer?: string;
  difficulty_band?: string;
  subject?: string;
  q?: string;
  limit?: number;
  offset?: number;
};

export async function queryQuestionBank(filters: QuestionBankFilterParams = {}) {
  const url = new URL("/queries/question-bank", API_BASE);
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "") continue;
    url.searchParams.set(key, String(value));
  }
  const res = await fetch(url);
  if (!res.ok) throw new Error(`question-bank ${res.status}`);
  return res.json() as Promise<QuestionBankQuery>;
}

export async function querySiteDiscovery() {
  const res = await fetch(new URL("/queries/site-discovery", API_BASE));
  if (!res.ok) throw new Error(`site-discovery ${res.status}`);
  return res.json() as Promise<SiteDiscoveryQuery>;
}

export async function queryCrawlScheduler() {
  const res = await fetch(new URL("/queries/crawl-scheduler", API_BASE));
  if (!res.ok) throw new Error(`crawl-scheduler ${res.status}`);
  return res.json() as Promise<CrawlSchedulerQuery>;
}

export async function queryAppSettings(studentId: string) {
  const url = new URL("/queries/app-settings", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`app-settings ${res.status}`);
  return res.json() as Promise<AppSettingsQuery>;
}

export async function queryStudentProfileOptions() {
  const res = await fetch(new URL("/queries/student-profile-options", API_BASE));
  if (!res.ok) throw new Error(`student-profile-options ${res.status}`);
  return res.json() as Promise<StudentProfileOptionsQuery>;
}

export async function uploadImage(file: File) {
  const data_base64 = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const comma = result.indexOf(",");
      resolve(comma >= 0 ? result.slice(comma + 1) : result);
    };
    reader.onerror = () => reject(new Error("read image failed"));
    reader.readAsDataURL(file);
  });
  const res = await fetch(new URL("/uploads/images", API_BASE), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      data_base64,
      filename: file.name,
      content_type: file.type || "image/jpeg",
    }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || `uploads ${res.status}`);
  }
  return res.json() as Promise<{ image_ref: string }>;
}

export async function postCommand(body: AilosCommand) {
  const res = await fetch(new URL("/commands", API_BASE), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || `commands ${res.status}`);
  }
  return res.json() as Promise<{
    status: string;
    command_type: string;
    detail: string;
    payload?: Record<string, unknown>;
  }>;
}

export { API_BASE };
