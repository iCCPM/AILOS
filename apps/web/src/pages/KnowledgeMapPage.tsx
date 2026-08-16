import { useEffect, useMemo, useState } from "react";
import {
  BLOOM_TONE_LABEL_ZH,
  COVERAGE_TONE_LABEL_ZH,
  type EmotionState,
  type KnowledgeMapQuery,
  type KnowledgePoint,
  type PageDataSource,
} from "@ailos/contracts";
import { BloomLegend } from "../components/BloomLegend";
import { EgoGraphPanel } from "../components/EgoGraphPanel";
import { SourceBadge } from "../components/SourceBadge";
import { queryEmotionState } from "../api/client";
import { loadKnowledgeMap } from "../mocks/load";
import {
  buildEgoGraph,
  drillSelectionForNode,
  layoutEgoGraph,
} from "./egoGraph";
import {
  childrenOf,
  coverageFor,
  hasLowerLevelChildren,
  leafToneFor,
  masteryFor,
} from "./knowledgeMapHelpers";

/** TP-24 emotion landed (anxiety soften via emotion API); map still awaits TP-11/TP-20. */
const source: PageDataSource = {
  mode: "mock",
  pending_tps: ["TP-11", "TP-20"],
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
  const base = loadKnowledgeMap();
  const [data, setData] = useState<KnowledgeMapQuery>(base);
  const points = data.knowledge_points;

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await queryEmotionState(base.student_profile.student_id);
        if (cancelled) return;
        const emotion = live.emotion_state as EmotionState;
        setData((prev) => ({
          ...prev,
          goal_portrait: {
            ...prev.goal_portrait,
            anxiety_softened: emotion.anxiety > prev.goal_portrait.anxiety_threshold,
          },
        }));
      } catch {
        /* keep mock anxiety_softened when API down */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [base.student_profile.student_id]);
  const softened = data.goal_portrait.anxiety_softened;

  const l1Nodes = useMemo(
    () => points.filter((kp) => kp.level === 1),
    [points],
  );
  const defaultL1 = l1Nodes[0]?.id ?? null;

  const [selectedL1, setSelectedL1] = useState<string | null>(defaultL1);
  const [selectedL2, setSelectedL2] = useState<string | null>(null);
  const [selectedL3, setSelectedL3] = useState<string | null>(null);
  const [selectedLeaf, setSelectedLeaf] = useState<string | null>(null);
  const [edgesOpen, setEdgesOpen] = useState(false);

  const l2Nodes = selectedL1 ? childrenOf(points, selectedL1, 2) : [];
  const l3Nodes = selectedL2 ? childrenOf(points, selectedL2, 3) : [];
  const l4Nodes = selectedL3
    ? childrenOf(points, selectedL3, 4)
    : selectedL2
      ? childrenOf(points, selectedL2, 4)
      : [];

  const nameById = useMemo(
    () => new Map(points.map((kp) => [kp.id, kp.name])),
    [points],
  );

  const focusId =
    selectedLeaf ?? selectedL3 ?? selectedL2 ?? selectedL1 ?? defaultL1;

  const egoModel = useMemo(() => {
    if (!focusId) return null;
    return buildEgoGraph(focusId, points, data.knowledge_edges, 2);
  }, [focusId, points, data.knowledge_edges]);

  const egoLayout = useMemo(() => {
    if (!egoModel) return null;
    return layoutEgoGraph(egoModel, points, data.knowledge_edges);
  }, [egoModel, points, data.knowledge_edges]);

  const selectedMastery = selectedLeaf
    ? masteryFor(data.mastery_states, selectedLeaf)
    : null;
  const selectedLeafMeta = selectedLeaf
    ? leafToneFor(selectedLeaf, data.goal_portrait)
    : null;

  function applyDrillSelection(id: string) {
    const path = drillSelectionForNode(id, points);
    setSelectedL1(path.l1);
    setSelectedL2(path.l2);
    setSelectedL3(path.l3);
    setSelectedLeaf(path.leaf);
  }

  function selectL1(id: string) {
    setSelectedL1(id);
    setSelectedL2(null);
    setSelectedL3(null);
    setSelectedLeaf(null);
  }

  function selectL2(id: string) {
    setSelectedL2(id);
    setSelectedL3(null);
    if (!hasLowerLevelChildren(points, id)) {
      setSelectedLeaf(id);
    } else {
      setSelectedLeaf(null);
    }
  }

  function selectL3(id: string) {
    setSelectedL3(id);
    if (!hasLowerLevelChildren(points, id)) {
      setSelectedLeaf(id);
    } else {
      setSelectedLeaf(null);
    }
  }

  function selectL4(id: string) {
    setSelectedLeaf(id);
  }

  return (
    <section className={`page${softened ? " map-softened" : ""}`}>
      <SourceBadge source={source} />
      <p className="muted tight wiring-note">
        图谱数据 TP-04、mastery 数据 TP-10 领域模型已落地，待真实 API 接线；anxiety
        弱化已接 TP-24 情绪 API（后端不可用时回落 mock）。
      </p>
      <h1>知识地图</h1>
      <p className="lead">
        从左到右逐层钻取；下方局部网显示选中节点附近的包含、前置与相关关系。颜色仍是同一套能力绿阶。
      </p>

      <div className="map-grid miller-cols" role="navigation" aria-label="知识地图逐层钻取">
        <MillerColumn
          title={levelLabel[1]}
          nodes={l1Nodes}
          selectedId={selectedL1}
          onSelect={selectL1}
          points={points}
          portrait={data.goal_portrait}
          mode="aggregate"
        />
        <MillerColumn
          title={levelLabel[2]}
          nodes={l2Nodes}
          selectedId={selectedL2}
          onSelect={selectL2}
          points={points}
          portrait={data.goal_portrait}
          mode="mixed"
          emptyHint={selectedL1 ? "这一层暂无主题" : "先点选左侧领域"}
        />
        <MillerColumn
          title={levelLabel[3]}
          nodes={l3Nodes}
          selectedId={selectedL3}
          onSelect={selectL3}
          points={points}
          portrait={data.goal_portrait}
          mode="mixed"
          emptyHint={
            selectedL2
              ? l4Nodes.length && !l3Nodes.length
                ? "本主题直接挂技能单元（无课时层）"
                : "这一层暂无课时"
              : "先点选左侧主题"
          }
        />
        <MillerColumn
          title={levelLabel[4]}
          nodes={l4Nodes}
          selectedId={selectedLeaf}
          onSelect={selectL4}
          points={points}
          portrait={data.goal_portrait}
          mode="leaf"
          emptyHint={
            selectedL3 || (selectedL2 && childrenOf(points, selectedL2, 4).length)
              ? "这一层暂无技能单元"
              : "点选课时（或无课时主题）后查看技能单元"
          }
        />
      </div>

      {egoModel && egoLayout && focusId ? (
        <EgoGraphPanel
          layout={egoLayout}
          edges={egoModel.edges}
          points={points}
          portrait={data.goal_portrait}
          nameById={nameById}
          centerId={focusId}
          onSelectNode={applyDrillSelection}
        />
      ) : null}

      <div className="panel soft">
        <h3>色例</h3>
        <p className="muted tight">叶子：已验证最高能力层级 · 聚合：达标覆盖率分档（同一绿阶；墨绿仅 100%）</p>
        <BloomLegend />
        <ul className="bloom-legend" aria-label="聚合覆盖率色例">
          {(
            [
              ["none", COVERAGE_TONE_LABEL_ZH.none],
              ["recall", COVERAGE_TONE_LABEL_ZH.recall],
              ["understand", COVERAGE_TONE_LABEL_ZH.understand],
              ["apply", COVERAGE_TONE_LABEL_ZH.apply],
              ["analyze", COVERAGE_TONE_LABEL_ZH.analyze],
            ] as const
          ).map(([tone, label]) => (
            <li key={tone}>
              <i className={`bloom-swatch tone-${tone}`} aria-hidden />
              <span>覆盖 {label}</span>
            </li>
          ))}
        </ul>
        <div className="coverage-sample" aria-label="聚合 100% 墨绿样例">
          <button type="button" className="node-btn bloom-edge tone-analyze" disabled>
            <strong>全部达标（样例）</strong>
            <span className="chip tone-analyze">已达标 8/8</span>
          </button>
        </div>
      </div>

      {selectedLeaf ? (
        <div className="panel leaf-detail">
          <h3>{nameById.get(selectedLeaf) ?? "技能单元"}</h3>
          <p className="muted tight">
            能力色阶：
            {BLOOM_TONE_LABEL_ZH[selectedLeafMeta?.tone ?? "none"]}
            {selectedLeafMeta?.lit ? " · 已达标" : ""}
          </p>
          {selectedMastery ? (
            <ul className="mastery-readout">
              <li>
                <span>连续掌握显示值</span>
                <strong>{selectedMastery.display_mastery.toFixed(4)}</strong>
              </li>
              <li>
                <span>证据次数</span>
                <strong>{selectedMastery.observation_count}</strong>
              </li>
              <li>
                <span>证据是否不足</span>
                {selectedMastery.evidence_insufficient ? (
                  <span className="chip warn">证据不足</span>
                ) : (
                  <strong>充足</strong>
                )}
              </li>
            </ul>
          ) : (
            <p className="muted">尚无 mastery 读模型（display_mastery）记录。</p>
          )}
          <p className="debug-meta">
            调试 · blend_formula_version=
            {selectedMastery?.blend_formula_version ?? "—"}
          </p>
        </div>
      ) : null}

      <details
        className="panel soft debug-edges"
        onToggle={(e) => {
          const el = e.currentTarget;
          if (!el.open) setEdgesOpen(false);
          else setEdgesOpen(true);
        }}
      >
        <summary>调试 · 原始关系（边）列表（{data.knowledge_edges.length}）</summary>
        {edgesOpen ? (
          <ul className="edge-list">
            {data.knowledge_edges.map((edge) => (
              <li key={`${edge.from_id}-${edge.to_id}-${edge.type}`}>
                {nameById.get(edge.from_id) ?? edge.from_id} —
                {EDGE_ZH[edge.type] ?? "关联"}→{" "}
                {nameById.get(edge.to_id) ?? edge.to_id}
              </li>
            ))}
          </ul>
        ) : null}
      </details>
    </section>
  );
}

function MillerColumn({
  title,
  nodes,
  selectedId,
  onSelect,
  points,
  portrait,
  mode,
  emptyHint,
}: {
  title: string;
  nodes: KnowledgePoint[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  points: KnowledgePoint[];
  portrait: ReturnType<typeof loadKnowledgeMap>["goal_portrait"];
  mode: "aggregate" | "leaf" | "mixed";
  emptyHint?: string;
}) {
  return (
    <div className="panel miller-col">
      <h2>{title}</h2>
      {nodes.length === 0 ? (
        <p className="muted tight">{emptyHint ?? "暂无节点"}</p>
      ) : (
        <ul className="node-list">
          {nodes.map((kp) => {
            const isLeaf =
              mode === "leaf" ||
              (mode === "mixed" && !hasLowerLevelChildren(points, kp.id));
            const selected = selectedId === kp.id;

            if (isLeaf) {
              const meta = leafToneFor(kp.id, portrait);
              return (
                <li key={kp.id} className="node-item">
                  <button
                    type="button"
                    className={`node-btn bloom-edge tone-${meta.tone}${selected ? " selected" : ""}`}
                    onClick={() => onSelect(kp.id)}
                    aria-pressed={selected}
                  >
                    <strong>{kp.name}</strong>
                    <span className={`chip tone-${meta.tone}`}>
                      {BLOOM_TONE_LABEL_ZH[meta.tone]}
                      {meta.lit ? " · 已达标" : ""}
                    </span>
                  </button>
                </li>
              );
            }

            const cov = coverageFor(points, kp.id, portrait);
            return (
              <li key={kp.id} className="node-item">
                <button
                  type="button"
                  className={`node-btn bloom-edge tone-${cov.tone}${selected ? " selected" : ""}`}
                  onClick={() => onSelect(kp.id)}
                  aria-pressed={selected}
                >
                  <strong>{kp.name}</strong>
                  <span className={`chip tone-${cov.tone}`}>
                    已达标 {cov.lit_count}/{cov.total_count}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
