import { useState } from "react";
import type { OpenMistakeCommand, PageDataSource } from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadMistakeBook } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-17", "TP-22"],
};

const stateHint: Record<string, string> = {
  Classified: "已分类，等待变式练习",
  VariantScheduled: "变式已安排，尚未再评",
  Resolved: "再评通过，闭环完成",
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
    setNotice(`已发出命令（仅前端）：${command.command_type}`);
  }

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>错题本</h1>
      <p className="lead">错题要走到再评才算 Resolved；收藏 alone 不算完成。</p>

      <ul className="mistake-list">
        {data.mistakes.map((m) => (
          <li key={m.id}>
            <button
              type="button"
              className={selected === m.id ? "panel mistake active" : "panel mistake"}
              onClick={() => openMistake(m.id)}
            >
              <div className="mistake-head">
                <strong>{m.error_type ?? "未分类"}</strong>
                <span className="chip">{m.state}</span>
              </div>
              <p>{m.ocr_text ?? "（无 OCR 文本）"}</p>
              <p className="muted">
                {stateHint[m.state] ?? m.state}
                {m.kp_ids?.length ? ` · ${m.kp_ids.join("、")}` : " · 未绑 L4 技能单元"}
              </p>
            </button>
          </li>
        ))}
      </ul>
      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
