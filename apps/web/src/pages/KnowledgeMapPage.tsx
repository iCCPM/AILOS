import type { PageDataSource } from "@ailos/contracts";
import { SourceBadge } from "../components/SourceBadge";
import { loadKnowledgeMap } from "../mocks/load";

const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-04"],
};

const levelLabel: Record<number, string> = {
  1: "L1 领域",
  2: "L2 主题",
  3: "L3 课时",
  4: "L4 技能单元",
};

export function KnowledgeMapPage() {
  const data = loadKnowledgeMap();
  const masteryByKp = new Map(
    data.mastery_states.map((m) => [m.knowledge_point_id, m]),
  );

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>知识地图</h1>
      <p className="lead">
        按 L1 领域 → L2 主题 → L3 课时 → L4 技能单元看见结构；掌握挂 L4，不是完成打卡。
      </p>

      <div className="map-grid">
        {[1, 2, 3, 4].map((level) => (
          <div key={level} className="panel">
            <h2>{levelLabel[level]}</h2>
            <ul className="node-list">
              {data.knowledge_points
                .filter((kp) => kp.level === level)
                .map((kp) => {
                  const mastery = masteryByKp.get(kp.id);
                  return (
                    <li key={kp.id} className="node-item">
                      <button type="button" className="node-btn">
                        <strong>{kp.name}</strong>
                        <span className="muted">{kp.id}</span>
                        {mastery ? (
                          <span className="chip">
                            p_know {mastery.p_know.toFixed(2)} · R{" "}
                            {mastery.retrievability.toFixed(2)} · {mastery.grain}
                          </span>
                        ) : (
                          <span className="chip quiet">尚无 L4 技能单元掌握行</span>
                        )}
                      </button>
                    </li>
                  );
                })}
            </ul>
          </div>
        ))}
      </div>

      <div className="panel soft">
        <h3>关系边（{data.knowledge_edges.length}）</h3>
        <ul className="edge-list">
          {data.knowledge_edges.map((edge) => (
            <li key={`${edge.from_id}-${edge.to_id}-${edge.type}`}>
              {edge.from_id} —{edge.type}→ {edge.to_id}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
