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
        speaker: "ailos",
        text: "收到啦。这只是前端原型回复，真正的编排会在 TP-18/19 接上。你愿意的话，我们还是从今日那一小步开始。",
        at: new Date().toISOString(),
      },
    ]);
    setDraft("");
    setNotice(`已发出命令（仅前端）：${command.command_type}`);
  }

  return (
    <section className="page companion-page">
      <SourceBadge source={source} />
      <h1>陪伴对话</h1>
      <p className="lead">可以聊聊卡点；不会催你打卡，也不会用积分推你。</p>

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
          placeholder="想说什么都可以，慢慢来"
        />
        <button type="submit" className="btn primary">
          发送
        </button>
      </form>
      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
