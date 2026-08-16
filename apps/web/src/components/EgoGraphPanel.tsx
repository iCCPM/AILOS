import {
  BLOOM_TONE_LABEL_ZH,
  type GoalPortraitView,
  type KnowledgePoint,
} from "@ailos/contracts";
import {
  coverageFor,
  hasLowerLevelChildren,
  leafToneFor,
} from "../pages/knowledgeMapHelpers";
import {
  EGO_NODE_H,
  EGO_NODE_W,
  STUDENT_EDGE_LABEL_ZH,
  type EgoEdge,
  type EgoLayout,
  type StudentEdgeType,
} from "../pages/egoGraph";

const EDGE_DASH: Record<StudentEdgeType, string | undefined> = {
  Contains: undefined,
  Prerequisite: "6 4",
  Related: "2 3",
};

function nodeVisual(
  id: string,
  points: KnowledgePoint[],
  portrait: GoalPortraitView,
): { tone: string; subtitle: string; isLeaf: boolean } {
  const isLeaf = !hasLowerLevelChildren(points, id);
  if (isLeaf) {
    const meta = leafToneFor(id, portrait);
    return {
      tone: meta.tone,
      subtitle: `${BLOOM_TONE_LABEL_ZH[meta.tone]}${meta.lit ? " · 已达标" : ""}`,
      isLeaf: true,
    };
  }
  const cov = coverageFor(points, id, portrait);
  return {
    tone: cov.tone,
    subtitle: `已达标 ${cov.lit_count}/${cov.total_count}`,
    isLeaf: false,
  };
}

function truncate(name: string, max = 8): string {
  return name.length > max ? `${name.slice(0, max)}…` : name;
}

function pairKey(a: string, b: string): string {
  return a < b ? `${a}||${b}` : `${b}||${a}`;
}

function edgePath(
  from: { x: number; y: number },
  to: { x: number; y: number },
  bend: number,
): string {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const mx = (from.x + to.x) / 2;
  const my = (from.y + to.y) / 2;
  const cx = mx - dy * (0.06 + bend * 0.04);
  const cy = my + dx * (0.06 + bend * 0.04);
  return `M ${from.x} ${from.y} Q ${cx} ${cy} ${to.x} ${to.y}`;
}

/** Perpendicular offset so co-terminal edge labels do not stack. */
function labelOffset(
  from: { x: number; y: number },
  to: { x: number; y: number },
  index: number,
  total: number,
): { x: number; y: number } {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len = Math.hypot(dx, dy) || 1;
  const nx = -dy / len;
  const ny = dx / len;
  const mid = (total - 1) / 2;
  const o = (index - mid) * 16;
  return { x: nx * o, y: ny * o };
}

export function EgoGraphPanel({
  layout,
  edges,
  points,
  portrait,
  nameById,
  centerId,
  onSelectNode,
}: {
  layout: EgoLayout;
  edges: EgoEdge[];
  points: KnowledgePoint[];
  portrait: GoalPortraitView;
  nameById: Map<string, string>;
  centerId: string;
  onSelectNode: (id: string) => void;
}) {
  const pos = new Map(layout.nodes.map((n) => [n.id, n]));

  const pairGroups = new Map<string, EgoEdge[]>();
  for (const e of edges) {
    const key = pairKey(e.from_id, e.to_id);
    const list = pairGroups.get(key) ?? [];
    list.push(e);
    pairGroups.set(key, list);
  }
  const edgeIndex = new Map<string, { index: number; total: number }>();
  for (const group of pairGroups.values()) {
    group.forEach((e, index) => {
      edgeIndex.set(`${e.from_id}|${e.to_id}|${e.type}`, {
        index,
        total: group.length,
      });
    });
  }

  return (
    <div className="panel ego-panel">
      <div className="portrait-topic-head">
        <h3>选中节点局部网</h3>
        <span className="chip quiet">1–2 跳 · 包含 / 前置 / 相关</span>
      </div>
      <p className="muted tight">
        中心：{nameById.get(centerId) ?? "节点"}。点网中节点可切换钻取选中。
      </p>
      <svg
        className="ego-svg"
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        role="img"
        aria-label="选中节点局部关系网"
      >
        <defs>
          <marker
            id="ego-arrow"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M 0 1.5 L 9 5 L 0 8.5 Z" fill="rgba(28, 47, 41, 0.45)" />
          </marker>
        </defs>

        {edges.map((e) => {
          const a = pos.get(e.from_id);
          const b = pos.get(e.to_id);
          if (!a || !b) return null;
          const meta = edgeIndex.get(`${e.from_id}|${e.to_id}|${e.type}`) ?? {
            index: 0,
            total: 1,
          };
          const midX = (a.x + b.x) / 2;
          const midY = (a.y + b.y) / 2;
          const off = labelOffset(a, b, meta.index, meta.total);
          const lx = midX + off.x;
          const ly = midY + off.y;
          return (
            <g key={`${e.from_id}-${e.to_id}-${e.type}`} className="ego-edge">
              <path
                d={edgePath(a, b, meta.index - (meta.total - 1) / 2)}
                fill="none"
                stroke="rgba(28, 47, 41, 0.4)"
                strokeWidth={e.type === "Contains" ? 1.6 : 1.35}
                strokeDasharray={EDGE_DASH[e.type]}
                markerEnd="url(#ego-arrow)"
              />
              <rect
                x={lx - 16}
                y={ly - 9}
                width={32}
                height={16}
                rx={4}
                fill="rgba(247, 250, 248, 0.92)"
                stroke="rgba(28, 47, 41, 0.12)"
              />
              <text
                x={lx}
                y={ly + 3.5}
                textAnchor="middle"
                className="ego-edge-label"
              >
                {STUDENT_EDGE_LABEL_ZH[e.type]}
              </text>
            </g>
          );
        })}

        {layout.nodes.map((n) => {
          const visual = nodeVisual(n.id, points, portrait);
          const name = nameById.get(n.id) ?? n.id;
          const selected = n.id === centerId;
          const textFill =
            visual.tone === "apply" || visual.tone === "analyze"
              ? "#f4fbf7"
              : "#1c2f29";
          return (
            <g
              key={n.id}
              className={`ego-node${selected ? " is-center" : ""}`}
              transform={`translate(${n.x - EGO_NODE_W / 2}, ${n.y - EGO_NODE_H / 2})`}
              onClick={() => onSelectNode(n.id)}
              role="button"
              tabIndex={0}
              onKeyDown={(ev) => {
                if (ev.key === "Enter" || ev.key === " ") {
                  ev.preventDefault();
                  onSelectNode(n.id);
                }
              }}
              style={{ cursor: "pointer" }}
            >
              <title>{name}</title>
              <rect
                width={EGO_NODE_W}
                height={EGO_NODE_H}
                rx={10}
                className={`ego-node-fill tone-${visual.tone}`}
                stroke={selected ? "var(--accent)" : "rgba(28, 47, 41, 0.14)"}
                strokeWidth={selected ? 2.4 : 1}
              />
              <text
                x={EGO_NODE_W / 2}
                y={visual.subtitle ? 17 : 26}
                textAnchor="middle"
                fill={textFill}
                className="ego-node-name"
              >
                {truncate(name, selected ? 9 : 8)}
              </text>
              {visual.subtitle ? (
                <text
                  x={EGO_NODE_W / 2}
                  y={34}
                  textAnchor="middle"
                  fill={textFill}
                  className="ego-node-meta"
                >
                  {visual.subtitle}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
      <ul className="ego-edge-legend" aria-label="边类型图例">
        <li>
          <i className="ego-swatch solid" aria-hidden />
          包含（实线）
        </li>
        <li>
          <i className="ego-swatch dashed" aria-hidden />
          前置（虚线）
        </li>
        <li>
          <i className="ego-swatch dotted" aria-hidden />
          相关（点线）
        </li>
      </ul>
    </div>
  );
}
