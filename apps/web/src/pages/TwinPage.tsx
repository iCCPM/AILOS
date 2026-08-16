import type { PageDataSource } from "@ailos/contracts";
import { GoalPortraitCard } from "../components/GoalPortraitCard";
import { SourceBadge } from "../components/SourceBadge";
import { loadTwinPanel } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-10", "TP-16", "TP-24"],
};

const emotionDims = [
  ["confidence", "自信"],
  ["frustration", "挫败"],
  ["anxiety", "焦虑"],
  ["boredom", "无聊"],
  ["engagement", "投入"],
] as const;

export function TwinPage() {
  const data = loadTwinPanel();
  const drum = data.twin_state.payload.constraint;
  const buffers = data.twin_state.payload.buffers;

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>Twin 面板</h1>
      <p className="lead">先看 Drum、缓冲与目标画像；完成率不是主指标。</p>

      <GoalPortraitCard portrait={data.goal_portrait} />

      <div className="twin-grid">
        <div className="panel drum-panel">
          <p className="eyebrow">当前 Drum</p>
          {drum?.is_drum ? (
            <>
              <h2>{drum.type}</h2>
              <p>目标技能单元：{drum.target_ref}</p>
              <dl className="meta-grid">
                <div>
                  <dt>score</dt>
                  <dd>{drum.score.toFixed(2)}</dd>
                </div>
                <div>
                  <dt>algorithm</dt>
                  <dd>{drum.algorithm_version}</dd>
                </div>
              </dl>
            </>
          ) : (
            <p>当前无 Drum（可能需要先设定 Goal）。</p>
          )}
        </div>

        <div className="panel">
          <h2>学习缓冲</h2>
          <ul className="buffer-list">
            {buffers.map((b) => (
              <li key={b.buffer_type} className={`buffer color-${b.color.toLowerCase()}`}>
                <strong>{b.buffer_type}</strong>
                <span>{b.color}</span>
                <span>消耗 {b.consumption_ratio.toFixed(2)}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <h2>情绪五维</h2>
          <p className="muted">source = {data.emotion_state.source}（规则写入，非 AI 直写）</p>
          <ul className="emotion-list">
            {emotionDims.map(([key, label]) => (
              <li key={key}>
                <span>{label}</span>
                <div className="bar">
                  <i style={{ width: `${data.emotion_state[key] * 100}%` }} />
                </div>
                <span>{data.emotion_state[key].toFixed(2)}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel soft">
          <h2>L4 技能单元掌握快照</h2>
          <ul className="edge-list">
            {data.mastery_states.map((m) => (
              <li key={m.knowledge_point_id}>
                {m.knowledge_point_id} · p_know {m.p_know.toFixed(2)} · R{" "}
                {m.retrievability.toFixed(2)} · grain={m.grain}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
