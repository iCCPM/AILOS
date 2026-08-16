import {
  BLOOM_TONE_LABEL_ZH,
  bloomToColorTone,
  type PageDataSource,
} from "@ailos/contracts";
import { BloomLegend } from "../components/BloomLegend";
import { SourceBadge } from "../components/SourceBadge";
import { loadKnowledgeMap } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-04", "TP-05", "TP-10", "TP-11", "TP-20"],
};

const levelLabel: Record<number, string> = {
  1: "领域",
  2: "主题",
  3: "课时",
  4: "技能单元",
};

const EDGE_ZH: Record<string, string> = {
  Contains: "包含",
  Prerequisite: "先学",
  Successor: "后继",
  Related: "相关",
  Transfer: "迁移",
  Equivalent: "等价",
  Derived: "派生",
  CrossSubject: "跨学科",
};

export function KnowledgeMapPage() {
  const data = loadKnowledgeMap();
  const nameById = new Map(data.knowledge_points.map((kp) => [kp.id, kp.name]));
  const bloomById = new Map(
    data.goal_portrait.topics.flatMap((t) =>
      t.cells.map((c) => [c.knowledge_point_id, c] as const),
    ),
  );

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>知识地图</h1>
      <p className="lead">
        从领域到技能单元一层层看清楚结构；颜色表示已经验证到的能力层级，不是题做了多少。
      </p>

      <div className="map-grid">
        {[1, 2, 3, 4].map((level) => (
          <div key={level} className="panel">
            <h2>{levelLabel[level]}</h2>
            <ul className="node-list">
              {data.knowledge_points
                .filter((kp) => kp.level === level)
                .map((kp) => {
                  const cell = bloomById.get(kp.id);
                  if (level === 4) {
                    const tone = bloomToColorTone(cell?.verified_highest_bloom ?? null);
                    return (
                      <li key={kp.id} className="node-item">
                        <button type="button" className={`node-btn bloom-edge tone-${tone}`}>
                          <strong>{kp.name}</strong>
                          <span className={`chip tone-${tone}`}>
                            {BLOOM_TONE_LABEL_ZH[tone]}
                            {cell?.lit ? " · 已达标" : ""}
                          </span>
                        </button>
                      </li>
                    );
                  }
                  return (
                    <li key={kp.id} className="node-item">
                      <button type="button" className="node-btn">
                        <strong>{kp.name}</strong>
                      </button>
                    </li>
                  );
                })}
            </ul>
            {level === 4 ? <BloomLegend /> : null}
          </div>
        ))}
      </div>

      <div className="panel soft">
        <h3>关系（{data.knowledge_edges.length}）</h3>
        <ul className="edge-list">
          {data.knowledge_edges.map((edge) => (
            <li key={`${edge.from_id}-${edge.to_id}-${edge.type}`}>
              {nameById.get(edge.from_id) ?? "节点"} —{EDGE_ZH[edge.type] ?? "关联"}→{" "}
              {nameById.get(edge.to_id) ?? "节点"}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
