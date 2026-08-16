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

const DEFAULT_OPEN_L1 = "ALG";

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
    ? "技能细节待展开"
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
        title={tile.name}
      >
        <span className="tile-name">{tile.name}</span>
        <span className="tile-meta">{label}</span>
      </button>
    </li>
  );
}

export function GoalPortraitCard({ portrait }: { portrait: GoalPortraitView }) {
  const softened = portrait.anxiety_softened;
  const defaultDrill = portrait.topics[0]?.l2_id ?? null;
  const [selectedL2, setSelectedL2] = useState<string | null>(defaultDrill);
  const [openL1, setOpenL1] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(portrait.panorama.map((d) => [d.l1_id, d.l1_id === DEFAULT_OPEN_L1])),
  );

  const drillTopic = useMemo(
    () => portrait.topics.find((t) => t.l2_id === selectedL2) ?? null,
    [portrait.topics, selectedL2],
  );

  const title = softened ? "本周前进方向" : "目标画像";
  const lead = softened
    ? "这周我们先看能轻轻往前走的方向，别把自己盯得太紧。"
    : `目标学校：${portrait.goal.target_school}。先看各个领域覆盖情况；点开已展开的板块，可以看到更细的技能色块。`;

  function toggleL1(l1Id: string) {
    setOpenL1((prev) => ({ ...prev, [l1Id]: !prev[l1Id] }));
  }

  return (
    <div className={`panel portrait-card${softened ? " softened" : ""}`}>
      <SourceBadge source={portraitSource} />
      <p className="eyebrow">{softened ? "情绪联动" : "目标画像"}</p>
      <h2>{title}</h2>
      <p className="lead tight">{lead}</p>
      {!softened ? (
        <p className="muted">看覆盖、看前进；灰色表示还没展开细节或不算开始。</p>
      ) : null}

      <section className="portrait-layer" aria-label="全景层">
        <h3>全景 · 数学各领域</h3>
        {portrait.panorama.map((domain) => {
          const expanded = openL1[domain.l1_id];
          return (
            <div key={domain.l1_id} className="portrait-domain">
              <button
                type="button"
                className="domain-toggle"
                onClick={() => toggleL1(domain.l1_id)}
                aria-expanded={expanded}
              >
                <strong>{domain.name}</strong>
                <span className="chip quiet">
                  {domain.topics.length} 个板块 · {expanded ? "收起" : "展开"}
                </span>
              </button>
              {expanded ? (
                <ul className="panorama-mosaic">
                  {domain.topics.map((tile) => (
                    <PanoramaTile
                      key={tile.l2_id}
                      tile={tile}
                      selected={selectedL2 === tile.l2_id}
                      onSelect={setSelectedL2}
                    />
                  ))}
                </ul>
              ) : null}
            </div>
          );
        })}
      </section>

      <section className="portrait-layer" aria-label="钻取层">
        <h3>细看 · 技能色块</h3>
        {drillTopic ? (
          <div className="portrait-topic">
            <div className="portrait-topic-head">
              <strong>{drillTopic.name}</strong>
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
          <p className="muted">这个板块的技能细节还在准备中，目前完整示例是「一元二次方程」。</p>
        ) : (
          <p className="muted">点选上方已展开的板块，查看技能色块。</p>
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
