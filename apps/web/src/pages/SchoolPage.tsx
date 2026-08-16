import { useEffect, useRef, useState, type FormEvent } from "react";
import type {
  CaptureHomeworkCommand,
  PageDataSource,
  ScheduleExamCommand,
  SchoolContextQuery,
} from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadSchoolContext } from "../mocks/load";
import { postCommand, querySchoolContext, uploadImage } from "../api/client";

/** TP-23 School Context — calendar / exam / homework photo; API down → local draft. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const DRAFT_KEY = "ailos.school.drafts";

type SchoolDraft = {
  exams: SchoolContextQuery["exam_schedules"];
  homework: SchoolContextQuery["homework_items"];
};

function loadDrafts(): SchoolDraft {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return { exams: [], homework: [] };
    const parsed = JSON.parse(raw) as SchoolDraft;
    return {
      exams: Array.isArray(parsed.exams) ? parsed.exams : [],
      homework: Array.isArray(parsed.homework) ? parsed.homework : [],
    };
  } catch {
    return { exams: [], homework: [] };
  }
}

function saveDrafts(draft: SchoolDraft) {
  localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
}

function mergeDraft(base: SchoolContextQuery, draft: SchoolDraft): SchoolContextQuery {
  const homework_items = [...draft.homework, ...base.homework_items];
  return {
    ...base,
    exam_schedules: [...draft.exams, ...base.exam_schedules],
    homework_items,
    homework_queue: homework_items.map((h) => ({
      due_at: h.due_at,
      subject: h.subject,
      source_ref: h.source_ref ?? h.id,
      status: h.status,
    })),
  };
}

function formatWhen(iso: string): string {
  try {
    return new Date(iso).toLocaleString("zh-CN", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function SchoolPage() {
  const fallback = loadSchoolContext();
  const [data, setData] = useState<SchoolContextQuery>(fallback);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const [examType, setExamType] = useState("midterm");
  const [examAt, setExamAt] = useState("2026-08-17T12:00");
  const [dueAt, setDueAt] = useState("2026-08-18T18:00");

  async function refresh() {
    const live = await querySchoolContext(fallback.student_profile.student_id);
    setData(live);
  }

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await querySchoolContext(fallback.student_profile.student_id);
        if (cancelled) return;
        setData(live);
        setNotice(null);
      } catch {
        if (cancelled) return;
        setData(mergeDraft(fallback, loadDrafts()));
        setNotice("后端暂不可用，先用本地学校草稿；启动 apps/api 后刷新即可接线。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  async function onScheduleExam(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    const studentId = data.student_profile.student_id;
    const at = new Date(examAt).toISOString();
    const command: ScheduleExamCommand = {
      command_type: "ScheduleExam",
      student_id: studentId,
      exam_type: examType,
      at,
      subjects: [data.student_profile.enabled_subjects[0] ?? "Mathematics"],
      weight: 0.8,
    };
    try {
      await postCommand(command);
      await refresh();
      setNotice("考试日程已写入；48 小时内系统新课会让路。");
    } catch {
      const draftExam = {
        id: `draft-exam-${Date.now()}`,
        student_id: studentId,
        exam_type: examType,
        at,
        subjects: [data.student_profile.enabled_subjects[0] ?? "Mathematics"],
        weight: 0.8,
      };
      const drafts = loadDrafts();
      drafts.exams = [draftExam, ...drafts.exams];
      saveDrafts(drafts);
      setData(mergeDraft(data, drafts));
      setNotice("后端暂不可用，考试日程已存本地草稿。");
    } finally {
      setBusy(false);
    }
  }

  async function onHomeworkPhoto(file: File | undefined) {
    if (!file || busy) return;
    setBusy(true);
    const studentId = data.student_profile.student_id;
    const due = new Date(dueAt).toISOString();
    const subject = data.student_profile.enabled_subjects[0] ?? "Mathematics";
    try {
      const { image_ref } = await uploadImage(file);
      const command: CaptureHomeworkCommand = {
        command_type: "CaptureHomework",
        student_id: studentId,
        photo_refs: [image_ref],
        due_at: due,
        subject,
      };
      await postCommand(command);
      await refresh();
      setNotice("作业照片已录入学校作业队列。");
    } catch {
      const item = {
        id: `draft-hw-${Date.now()}`,
        student_id: studentId,
        content_item_id: null,
        photo_refs: [`local://${file.name}`],
        parsed: false,
        due_at: due,
        subject,
        source_ref: `draft-hw-${Date.now()}`,
        status: "open",
      };
      const drafts = loadDrafts();
      drafts.homework = [item, ...drafts.homework];
      saveDrafts(drafts);
      setData(mergeDraft(data, drafts));
      setNotice("后端暂不可用，作业拍照已存本地草稿。");
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  const priority = data.planning_priority;

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>学校日程</h1>
      <p className="lead">学校是主系统：考试与作业优先于系统新课。</p>

      <div className="panel">
        <h2>规划优先级</h2>
        <p>
          {priority.exam_within_48h
            ? "当前处于考试 48 小时窗口：系统新课让路。"
            : "近期无考试窗口；校内作业仍优先于系统任务。"}
        </p>
        <p className="muted">{priority.priority_rank_note}</p>
      </div>

      <div className="panel">
        <h2>校历</h2>
        <p className="muted">
          {data.school_calendar.year} · {data.school_calendar.region}
        </p>
        <ul className="plain-list">
          {data.school_calendar.days.map((d) => (
            <li key={`${d.date}-${d.kind}`}>
              {d.date} · {d.label ?? d.kind}
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h2>考试日程</h2>
        <ul className="plain-list">
          {data.exam_schedules.map((ex) => (
            <li key={ex.id}>
              <strong>{ex.exam_type}</strong> · {formatWhen(ex.at)} ·{" "}
              {ex.subjects.join("、")}
            </li>
          ))}
        </ul>
        <form className="stack-form" onSubmit={(e) => void onScheduleExam(e)}>
          <label>
            考试类型
            <input
              value={examType}
              onChange={(e) => setExamType(e.target.value)}
              required
            />
          </label>
          <label>
            开始时间
            <input
              type="datetime-local"
              value={examAt}
              onChange={(e) => setExamAt(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn primary" disabled={busy}>
            登记考试
          </button>
        </form>
      </div>

      <div className="panel">
        <h2>作业拍照</h2>
        <ul className="plain-list">
          {data.homework_queue.map((q, i) => (
            <li key={`${q.source_ref}-${i}`}>
              {q.subject} · 截止 {formatWhen(q.due_at)} · {q.status}
            </li>
          ))}
        </ul>
        <label>
          截止时间
          <input
            type="datetime-local"
            value={dueAt}
            onChange={(e) => setDueAt(e.target.value)}
          />
        </label>
        <div className="actions primary-row">
          <button
            type="button"
            className="btn primary"
            disabled={busy}
            onClick={() => fileRef.current?.click()}
          >
            {busy ? "正在录入…" : "拍照录入作业"}
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="sr-only"
            aria-label="选择作业照片"
            onChange={(e) => void onHomeworkPhoto(e.target.files?.[0])}
          />
        </div>
      </div>

      <div className="panel">
        <h2>官方课表同步</h2>
        <p className="muted">{data.class_schedule_sync.message}</p>
      </div>

      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
