import { useState } from "react";
import type { OpenMistakeCommand, PageDataSource } from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { errorTypeLabel, kpLabel, mistakeStateLabel } from "../labels";
import { loadMistakeBook } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-17", "TP-22"],
};

const stateHint: Record<string, string> = {
  Classified: "已经分好类，接下来做变式练习",
  VariantScheduled: "变式已安排，还没再评",
  Reassessed: "已经再评过，等待闭环判定",
  Resolved: "再评通过，这道错题闭环完成",
};

export function MistakesPage() {
  const data = loadMistakeBook();
  const [selected, setSelected] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function openMistake(mistakeId: string) {
    setSelected(mistakeId);
    const command: OpenMistakeCommand = {
      command_type: "OpenMistake",
      student_id: data.student_profile.student_id,
      mistake_id: mistakeId,
    };
    setNotice("已打开这道错题（原型）。");
    void command;
  }

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>错题本</h1>
      <p className="lead">错题要走到再评，才算真正闭环；光收藏还不够。</p>

      <div className="actions primary-row">
        <button type="button" className="btn primary">
          拍照录入错题
        </button>
        <span className="muted">拍照为主，打字为辅</span>
      </div>

      <ul className="mistake-list">
        {data.mistakes.map((m) => (
          <li key={m.id}>
            <button
              type="button"
              className={selected === m.id ? "panel mistake active" : "panel mistake"}
              onClick={() => openMistake(m.id)}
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
