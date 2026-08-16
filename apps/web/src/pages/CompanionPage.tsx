import { useMemo, useState, type FormEvent } from "react";
import type { PageDataSource, SendCompanionMessageCommand } from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadCompanionChat } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-18", "TP-19"],
};

type ChatLine = {
  id: string;
  speaker: string;
  text: string;
  at: string;
};

export function CompanionPage() {
  const data = loadCompanionChat();
  const initial = useMemo<ChatLine[]>(
    () =>
      data.interactions.map((ev) => ({
        id: ev.event_id,
        speaker: String(ev.payload.speaker ?? "unknown"),
        text: String(ev.payload.text ?? ""),
        at: ev.occurred_at,
      })),
    [data.interactions],
  );
  const [lines, setLines] = useState(initial);
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;

    const command: SendCompanionMessageCommand = {
      command_type: "SendCompanionMessage",
      student_id: data.student_profile.student_id,
      text,
    };

    setLines((prev) => [
      ...prev,
      {
        id: `local-${prev.length + 1}`,
        speaker: "student",
        text,
        at: new Date().toISOString(),
      },
      {
        id: `local-reply-${prev.length + 1}`,
        speaker: "redmancy",
        text: "我听到了。你要是愿意，我们也可以先从今天那一小步里最轻松的部分开始。",
        at: new Date().toISOString(),
      },
    ]);
    setDraft("");
    setNotice(null);
    void command;
  }

  return (
    <section className="page companion-page">
      <SourceBadge source={source} />
      <h1>和 Redmancy 聊聊</h1>
      <p className="lead">卡住了、累了、或者只是想说一句，都可以。</p>

      <div className="chat panel">
        {lines.map((line) => (
          <div
            key={line.id}
            className={line.speaker === "student" ? "bubble me" : "bubble them"}
          >
            <p>{line.text}</p>
            <time dateTime={line.at}>{new Date(line.at).toLocaleString("zh-CN")}</time>
          </div>
        ))}
      </div>

      <form className="composer" onSubmit={onSubmit}>
        <label className="sr-only" htmlFor="companion-draft">
          输入消息
        </label>
        <input
          id="companion-draft"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="想说什么都可以"
        />
        <button
          type="button"
          className="btn ghost"
          title="语音对话即将到来"
          aria-label="语音对话即将到来"
        >
          语音
        </button>
        <button type="submit" className="btn primary">
          发送
        </button>
      </form>
      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
