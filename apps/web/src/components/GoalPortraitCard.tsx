import {
  BLOOM_TONE_LABEL_ZH,
  bloomToColorTone,
  type GoalPortraitL4Cell,
  type GoalPortraitView,
  type PageDataSource,
} from "@ailos/contracts";
import { BloomLegend } from "./BloomLegend";
import { SourceBadge } from "./SourceBadge";

const portraitSource: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-05", "TP-10", "TP-11", "TP-20"],
};

function CellTile({ cell }: { cell: GoalPortraitL4Cell }) {
  const tone = bloomToColorTone(cell.verified_highest_bloom);
  return (
    <li>
      <button
        type="button"
        className={`bloom-tile tone-${tone}${cell.lit ? " lit" : ""}`}
        title={`${cell.name} · ${BLOOM_TONE_LABEL_ZH[tone]}${cell.lit ? " · 已达标" : ""}`}
      >
        <span className="tile-name">{cell.name}</span>
        <span className="tile-meta">{BLOOM_TONE_LABEL_ZH[tone]}</span>
      </button>
    </li>
  );
}

export function GoalPortraitCard({ portrait }: { portrait: GoalPortraitView }) {
  const softened = portrait.anxiety_softened;
  const title = softened ? "本周前进方向" : "目标画像";
  const lead = softened
    ? "焦虑偏高时，我们先看这周能轻轻推进的方向，不盯未点亮的格子。"
    : `目标学校：${portrait.goal.target_school}。色块表示每个 L4 技能单元已验证的最高 Bloom 层级；板块全绿 = 达到目标层级，不是绝对最高层。`;

  return (
    <div className={`panel portrait-card${softened ? " softened" : ""}`}>
      <SourceBadge source={portraitSource} />
      <p className="eyebrow">{softened ? "Emotion 联动" : "Goal Portrait"}</p>
      <h2>{title}</h2>
      <p className="lead tight">{lead}</p>
      {!softened ? (
        <p className="muted">覆盖式进展 · 不展示分数缺口</p>
      ) : null}

      {portrait.topics.map((topic) => (
        <div key={topic.l2_id} className="portrait-topic">
          <div className="portrait-topic-head">
            <strong>{topic.name}</strong>
            <span className="chip">
              已达标 {topic.lit_count}/{topic.total_count}
            </span>
          </div>
          <ul className="bloom-mosaic">
            {topic.cells.map((cell) => (
              <CellTile key={cell.knowledge_point_id} cell={cell} />
            ))}
          </ul>
        </div>
      ))}

      <BloomLegend />

      <div className="week-trend">
        <h3>周趋势</h3>
        <ul className="edge-list">
          {portrait.week_trends.map((w) => (
            <li key={w.week_label}>
              {w.week_label} · 新点亮 {w.newly_lit_count} 个技能单元
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
