import { useState } from "react";
import { Link } from "react-router-dom";
import type { PageDataSource, StartNextActionCommand } from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadTodayView } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-13", "TP-20"],
};

export function TodayPage() {
  const data = loadTodayView();
  const action = data.next_action;
  const [notice, setNotice] = useState<string | null>(null);

  function onStart() {
    const command: StartNextActionCommand = {
      command_type: "StartNextAction",
      student_id: data.student_profile.student_id,
      plan_item_id: action?.plan_item_id ?? null,
    };
    setNotice(`已发出命令（仅前端）：${command.command_type}，尚未接后端。`);
  }

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>今日视图</h1>
      <p className="lead">不着急刷完，先做系统认为最值得的下一步。</p>

      <div className="panel hero-panel">
        <p className="eyebrow">Next Action</p>
        {action ? (
          <>
            <h2>{action.title}</h2>
            <p>{action.rationale}</p>
            <dl className="meta-grid">
              <div>
                <dt>类型</dt>
                <dd>{action.type}</dd>
              </div>
              <div>
                <dt>预计</dt>
                <dd>{action.estimated_minutes} 分钟</dd>
              </div>
              <div>
                <dt>技能单元</dt>
                <dd>{action.knowledge_point_ids.join("、")}</dd>
              </div>
            </dl>
            <div className="actions">
              <button type="button" className="btn primary" onClick={onStart}>
                开始这一步
              </button>
              <Link className="btn ghost" to="/companion">
                先聊聊
              </Link>
            </div>
          </>
        ) : (
          <p>今天还没有下一步，先去设定目标吧。</p>
        )}
        {notice ? <p className="notice">{notice}</p> : null}
      </div>

      <div className="panel soft">
        <h3>此刻状态（摘要）</h3>
        <p>
          Drum：{data.twin_state.payload.constraint?.type ?? "无"} · 情绪投入{" "}
          {Math.round(data.emotion_state.engagement * 100)}%
        </p>
        <p className="muted">
          启用学科：{data.student_profile.enabled_subjects.join("、")} · 目标考试{" "}
          {data.student_profile.target_exam}
        </p>
      </div>
    </section>
  );
}
