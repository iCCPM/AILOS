import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  CompanionChatQuery,
  PageDataSource,
  RequestExamItemCommand,
  RequestTeachingCommand,
  SendCompanionMessageCommand,
} from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadCompanionChat } from "../mocks/load";
import { postCommand, queryCompanionChat } from "../api/client";

/** TP-18/TP-19 domain landed + HTTP slice wired; no pending tutor TPs. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

type ChatLine = {
  id: string;
  speaker: string;
  text: string;
  at: string;
};

function visibleChatText(raw: unknown): string {
  if (typeof raw !== "string") return String(raw ?? "");
  let current = raw.trim();
  for (let i = 0; i < 4; i += 1) {
    if (!current || (current[0] !== "{" && current[0] !== "[")) return current;
    try {
      const loaded = JSON.parse(current) as unknown;
      if (loaded && typeof loaded === "object" && !Array.isArray(loaded)) {
        const obj = loaded as Record<string, unknown>;
        const nested =
          obj.message ?? obj.explanation ?? obj.text ?? obj.content ?? obj.reply;
        if (typeof nested === "string" && nested.trim()) {
          current = nested.trim();
          continue;
        }
      }
      return current;
    } catch {
      return current;
    }
  }
  return current;
}

function linesFromQuery(data: CompanionChatQuery): ChatLine[] {
  return data.interactions.map((ev) => ({
    id: ev.event_id,
    speaker: String(ev.payload.speaker ?? ev.payload.role ?? "unknown"),
    text: visibleChatText(
      String(
        ev.payload.text ?? ev.payload.message ?? ev.payload.explanation ?? "",
      ),
    ),
    at: ev.occurred_at,
  }));
}

export function CompanionPage() {
  const fallback = loadCompanionChat();
  const [studentId, setStudentId] = useState(fallback.student_profile.student_id);
  const [lines, setLines] = useState<ChatLine[]>(() => linesFromQuery(fallback));
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [apiLive, setApiLive] = useState(false);
  const chatRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = chatRef.current;
    if (!el) return;
    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [lines]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = await queryCompanionChat(fallback.student_profile.student_id);
        if (cancelled) return;
        setStudentId(data.student_profile.student_id);
        const next = linesFromQuery(data);
        if (next.length > 0) setLines(next);
        setApiLive(true);
        setNotice(null);
      } catch {
        if (cancelled) return;
        setApiLive(false);
        setNotice("后端暂不可用，先用本地草稿对话；启动 apps/api 后刷新即可接线。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;

    const command: SendCompanionMessageCommand = {
      command_type: "SendCompanionMessage",
      student_id: studentId,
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
    ]);
    setDraft("");

    if (!apiLive) {
      setLines((prev) => [
        ...prev,
        {
          id: `local-reply-${prev.length + 1}`,
          speaker: "redmancy",
          text: "我听到了。你要是愿意，我们也可以先从今天那一小步里最轻松的部分开始。",
          at: new Date().toISOString(),
        },
      ]);
      void command;
      return;
    }

    try {
      const result = await postCommand(command);
      const replyText = visibleChatText(
        String(
          (result.payload as { text?: string } | undefined)?.text ?? "我在呢。",
        ),
      );
      setLines((prev) => [
        ...prev,
        {
          id: `api-reply-${prev.length + 1}`,
          speaker: "redmancy",
          text: replyText,
          at: new Date().toISOString(),
        },
      ]);
      setNotice(null);
    } catch (err) {
      setNotice(`发送失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onTeach() {
    const command: RequestTeachingCommand = {
      command_type: "RequestTeaching",
      student_id: studentId,
      topic: "求根公式符号别记反",
      knowledge_point_ids: ["ALG-QUAD-L4-formula"],
    };
    if (!apiLive) {
      setNotice("教学讲解需要 API；请先启动 apps/api。");
      return;
    }
    try {
      const result = await postCommand(command);
      const payload = result.payload as {
        message?: string;
        mastery_touched?: boolean;
      };
      setLines((prev) => [
        ...prev,
        {
          id: `teach-${prev.length + 1}`,
          speaker: "redmancy",
          text: visibleChatText(
            String(payload.message ?? "讲解已生成（不升掌握）。"),
          ),
          at: new Date().toISOString(),
        },
      ]);
      if (payload.mastery_touched) {
        setNotice("异常：讲解不应触达掌握度");
      } else {
        setNotice("讲解完成（不升掌握）。");
      }
    } catch (err) {
      setNotice(`讲解失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onExamItem() {
    const command: RequestExamItemCommand = {
      command_type: "RequestExamItem",
      student_id: studentId,
      knowledge_point_ids: ["ALG-QUAD-L4-formula"],
      competency: "apply",
    };
    if (!apiLive) {
      setNotice("出题需要 API；请先启动 apps/api。");
      return;
    }
    try {
      const result = await postCommand(command);
      const payload = result.payload as {
        source?: string;
        question?: { stem?: string };
        draft?: { content_body?: string };
      };
      const text =
        payload.source === "bank"
          ? `题库题：${payload.question?.stem ?? ""}`
          : `出题草案（未入库）：${payload.draft?.content_body ?? ""}`;
      setLines((prev) => [
        ...prev,
        {
          id: `exam-${prev.length + 1}`,
          speaker: "redmancy",
          text,
          at: new Date().toISOString(),
        },
      ]);
      setNotice(
        payload.source === "bank"
          ? "已从 published 题库选题。"
          : "无题库命中，已停放出题草案（不做自动入库）。",
      );
    } catch (err) {
      setNotice(`出题失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  return (
    <section className="page companion-page">
      <SourceBadge source={source} />
      <h1>和 Redmancy 聊聊</h1>
      <p className="lead">卡住了、累了、或者只是想说一句，都可以。</p>

      <div className="chat panel" ref={chatRef}>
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

      <div className="composer-actions" style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem" }}>
        <button type="button" className="btn ghost" onClick={() => void onTeach()}>
          讲解一下
        </button>
        <button type="button" className="btn ghost" onClick={() => void onExamItem()}>
          来一道题
        </button>
      </div>

      <form className="composer" onSubmit={(e) => void onSubmit(e)}>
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
