/** Thin HTTP client for TP-19 companion / tutor + TP-24 emotion wiring. */

import type {
  AilosCommand,
  CompanionChatQuery,
  EmotionStateQuery,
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

export async function queryEmotionState(studentId: string) {
  const url = new URL("/queries/emotion-state", API_BASE);
  url.searchParams.set("student_id", studentId);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`emotion-state ${res.status}`);
  return res.json() as Promise<EmotionStateQuery>;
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
