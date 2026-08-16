import { useMemo, useState } from "react";
import {
  BLOOM_TONE_LABEL_ZH,
  bloomToColorTone,
  type GoalPortraitL2Tile,
  type GoalPortraitL4Cell,
  type GoalPortraitView,
  type PageDataSource,
} from "@ailos/contracts";
import { BloomLegend } from "./BloomLegend";
import { SourceBadge } from "./SourceBadge";

const portraitSource: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-04", "TP-05", "TP-10", "TP-11", "TP-20"],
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

function PanoramaTile({
  tile,
  selected,
  onSelect,
}: {
  tile: GoalPortraitL2Tile;
  selected: boolean;
  onSelect: (l2Id: string) => void;
}) {
  const pending = tile.l4_status === "pending";
  const label = pending
    ? "L4 待展开"
    : `已达标 ${tile.lit_count}/${tile.total_count}`;
  return (
    <li>
      <button
        type="button"
        className={`panorama-tile tone-${tile.summary_tone}${selected ? " selected" : ""}${
          pending ? " pending" : ""
        }`}
        onClick={() => onSelect(tile.l2_id)}
        aria-pressed={selected}
        title={`${tile.l2_id} · ${tile.name}`}
      >
        <span className="tile-name">{tile.name}</span>
        <span className="tile-id">{tile.l2_id}</span>
        <span className="tile-meta">{label}</span>
      </button>
    </li>
  );
}

export function GoalPortraitCard({ portrait }: { portrait: GoalPortraitView }) {
  const softened = portrait.anxiety_softened;
  const defaultDrill = portrait.topics[0]?.l2_id ?? null;
  const [selectedL2, setSelectedL2] = useState<string | null>(defaultDrill);

  const drillTopic = useMemo(
    () => portrait.topics.find((t) => t.l2_id === selectedL2) ?? null,
    [portrait.topics, selectedL2],
  );

  const title = softened ? "本周前进方向" : "目标画像";
  const lead = softened
    ? "焦虑偏高时，我们先看这周能轻轻推进的方向，不盯未点亮的格子。"
    : `目标学校：${portrait.goal.target_school}。全景按数学 L1/L2 覆盖展示；点开已展开板块可看 L4 技能单元绿阶。`;

  function onSelectTile(l2Id: string) {
    const tile = portrait.panorama.flatMap((d) => d.topics).find((t) => t.l2_id === l2Id);
    if (!tile) return;
    if (tile.l4_status === "pending") {
      setSelectedL2(l2Id);
      return;
    }
    setSelectedL2(l2Id);
  }

  return (
    <div className={`panel portrait-card${softened ? " softened" : ""}`}>
      <SourceBadge source={portraitSource} />
      <p className="eyebrow">{softened ? "Emotion 联动" : "Goal Portrait"}</p>
      <h2>{title}</h2>
      <p className="lead tight">{lead}</p>
      {!softened ? (
        <p className="muted">覆盖式进展 · 不展示分数缺口 · 灰=未开始/L4 待展开</p>
      ) : null}

      <section className="portrait-layer" aria-label="全景层">
        <h3>全景层 · 数学 L1 / L2</h3>
        {portrait.panorama.map((domain) => (
          <div key={domain.l1_id} className="portrait-domain">
            <div className="portrait-topic-head">
              <strong>
                {domain.name} <span className="muted">({domain.l1_id})</span>
              </strong>
              <span className="chip quiet">{domain.topics.length} 板块</span>
            </div>
            <ul className="panorama-mosaic">
              {domain.topics.map((tile) => (
                <PanoramaTile
                  key={tile.l2_id}
                  tile={tile}
                  selected={selectedL2 === tile.l2_id}
                  onSelect={onSelectTile}
                />
              ))}
            </ul>
          </div>
        ))}
      </section>

      <section className="portrait-layer" aria-label="钻取层">
        <h3>钻取层 · L4 技能单元</h3>
        {drillTopic ? (
          <div className="portrait-topic">
            <div className="portrait-topic-head">
              <strong>
                {drillTopic.name} <span className="muted">({drillTopic.l2_id})</span>
              </strong>
              <span className="chip">
                已达标 {drillTopic.lit_count}/{drillTopic.total_count}
              </span>
            </div>
            <ul className="bloom-mosaic">
              {drillTopic.cells.map((cell) => (
                <CellTile key={cell.knowledge_point_id} cell={cell} />
              ))}
            </ul>
          </div>
        ) : selectedL2 ? (
          <p className="muted">
            {selectedL2} 尚无 L4 展开（范例仅 ALG-QUAD）。灰态表示待内容治理展开。
          </p>
        ) : (
          <p className="muted">点选上方已展开板块，查看 L4 绿阶马赛克。</p>
        )}
      </section>

      <BloomLegend />

      <p className="subjects-note">{portrait.other_subjects_note}</p>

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
