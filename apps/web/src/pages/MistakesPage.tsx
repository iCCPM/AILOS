import { useEffect, useRef, useState } from "react";
import type {
  CaptureMistakePhotoCommand,
  Mistake,
  MistakeBookQuery,
  OpenMistakeCommand,
  PageDataSource,
} from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { errorTypeLabel, kpLabel, mistakeStateLabel } from "../labels";
import { loadMistakeBook } from "../mocks/load";
import { postCommand, queryMistakeBook, uploadImage } from "../api/client";

/** TP-22/23: Mistake book HTTP + CaptureMistakePhoto; API down → local draft. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const DRAFT_KEY = "ailos.mistakes.photo_drafts";

const stateHint: Record<string, string> = {
  Classified: "已经分好类，接下来做变式练习",
  VariantScheduled: "变式已安排，还没再评",
  Reassessed: "已经再评过，等待闭环判定",
  Resolved: "再评通过，这道错题闭环完成",
};

type PhotoDraft = {
  id: string;
  student_id: string;
  image_ref: string;
  ocr_text: string | null;
  created_at: string;
};

function loadPhotoDrafts(): PhotoDraft[] {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as PhotoDraft[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function savePhotoDrafts(drafts: PhotoDraft[]) {
  localStorage.setItem(DRAFT_KEY, JSON.stringify(drafts));
}

function draftAsMistake(d: PhotoDraft): Mistake {
  return {
    id: d.id,
    student_id: d.student_id,
    source_attempt_id: null,
    image_ref: d.image_ref,
    ocr_text: d.ocr_text ?? "（本地草稿，待上传识别）",
    error_type: null,
    root_family: null,
    kp_ids: null,
    state: "Detected",
    pattern_id: null,
    last_event_id: d.id,
  };
}

export function MistakesPage() {
  const fallback = loadMistakeBook();
  const [data, setData] = useState<MistakeBookQuery>(fallback);
  const [selected, setSelected] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await queryMistakeBook(fallback.student_profile.student_id);
        if (cancelled) return;
        setData(live);
        setNotice(null);
      } catch {
        if (cancelled) return;
        const drafts = loadPhotoDrafts().map(draftAsMistake);
        setData({
          ...fallback,
          mistakes: [...drafts, ...fallback.mistakes],
        });
        setNotice("后端暂不可用，先用本地草稿错题本；启动 apps/api 后刷新即可接线。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  async function openMistake(mistakeId: string) {
    setSelected(mistakeId);
    const command: OpenMistakeCommand = {
      command_type: "OpenMistake",
      student_id: data.student_profile.student_id,
      mistake_id: mistakeId,
    };
    try {
      await postCommand(command);
      setNotice("已打开这道错题。");
    } catch {
      setNotice("已打开这道错题（本地草稿；后端暂不可用）。");
    }
  }

  async function onPhotoSelected(file: File | undefined) {
    if (!file || busy) return;
    setBusy(true);
    const studentId = data.student_profile.student_id;
    try {
      const { image_ref } = await uploadImage(file);
      const command: CaptureMistakePhotoCommand = {
        command_type: "CaptureMistakePhoto",
        student_id: studentId,
        image_ref,
        subject: data.student_profile.enabled_subjects[0] ?? "Mathematics",
      };
      await postCommand(command);
      const live = await queryMistakeBook(studentId);
      setData(live);
      setNotice("拍照已录入，识别结果已写入错题本。");
    } catch {
      const draft: PhotoDraft = {
        id: `draft-${Date.now()}`,
        student_id: studentId,
        image_ref: `local://${file.name}`,
        ocr_text: `本地草稿：${file.name}`,
        created_at: new Date().toISOString(),
      };
      const drafts = [draft, ...loadPhotoDrafts()];
      savePhotoDrafts(drafts);
      setData({
        ...data,
        mistakes: [draftAsMistake(draft), ...data.mistakes],
      });
      setNotice("后端暂不可用，已保存本地拍照草稿；联网后可再上传。");
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>错题本</h1>
      <p className="lead">错题要走到再评，才算真正闭环；光收藏还不够。</p>

      <div className="actions primary-row">
        <button
          type="button"
          className="btn primary"
          disabled={busy}
          onClick={() => fileRef.current?.click()}
        >
          {busy ? "正在录入…" : "拍照录入错题"}
        </button>
        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          aria-label="选择错题照片"
          onChange={(e) => void onPhotoSelected(e.target.files?.[0])}
        />
        <span className="muted">拍照为主，打字为辅</span>
      </div>

      <ul className="mistake-list">
        {data.mistakes.map((m) => (
          <li key={m.id}>
            <button
              type="button"
              className={selected === m.id ? "panel mistake active" : "panel mistake"}
              onClick={() => void openMistake(m.id)}
            >
              <div className="mistake-head">
                <strong>{errorTypeLabel(m.error_type)}</strong>
                <span className="chip">{mistakeStateLabel(m.state)}</span>
              </div>
              <p>{m.ocr_text ?? "（还没有识别文字）"}</p>
              <p className="muted">
                {stateHint[m.state] ?? mistakeStateLabel(m.state)}
                {m.kp_ids?.length
                  ? ` · ${m.kp_ids.map(kpLabel).join("、")}`
                  : " · 还没绑到具体技能"}
              </p>
            </button>
          </li>
        ))}
      </ul>
      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
