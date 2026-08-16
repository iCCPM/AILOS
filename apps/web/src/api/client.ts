/** Thin HTTP client for TP-19 companion / tutor + TP-22 mistake + TP-24 emotion + TP-26 content. */

import type {
  AilosCommand,
  CompanionChatQuery,
  ContentProgressQuery,
  ContentSourcesQuery,
  EmotionStateQuery,
  KnowledgeMapQuery,
  MistakeBookQuery,
  SiteDiscoveryQuery,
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

export async function querySiteDiscovery() {
  const res = await fetch(new URL("/queries/site-discovery", API_BASE));
  if (!res.ok) throw new Error(`site-discovery ${res.status}`);
  return res.json() as Promise<SiteDiscoveryQuery>;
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
