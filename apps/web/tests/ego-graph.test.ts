import { describe, expect, it } from "vitest";
import {
  buildEgoGraph,
  drillSelectionForNode,
  EGO_NODE_H,
  EGO_NODE_W,
  EGO_VIEW_PAD,
  layoutEgoGraph,
  STUDENT_EDGE_TYPES,
} from "../src/pages/egoGraph";
import { loadKnowledgeMap } from "../src/mocks/load";

describe("knowledge map ego graph", () => {
  const data = loadKnowledgeMap();
  const points = data.knowledge_points;
  const edges = data.knowledge_edges;

  it("builds 1–2 hop neighborhood around ALG-QUAD with student edge subset", () => {
    const model = buildEgoGraph("ALG-QUAD", points, edges, 2);
    expect(model.center_id).toBe("ALG-QUAD");
    expect(model.node_ids).toContain("ALG");
    expect(model.node_ids).toContain("ALG-QUAD-L3-solve");
    expect(model.node_ids).toContain("ALG-FAC"); // prereq
    expect(model.hops.get("ALG")).toBe(1);
    // Tree: parent + children + grandchildren; relational fan-out stays bounded.
    expect(model.node_ids.length).toBeLessThanOrEqual(40);
    expect(model.edges.every((e) => STUDENT_EDGE_TYPES.includes(e.type))).toBe(
      true,
    );
    expect(model.edges.some((e) => e.type === "Contains")).toBe(true);
    expect(model.edges.some((e) => e.type === "Prerequisite")).toBe(true);
    const types = new Set(model.edges.map((e) => e.type as string));
    expect(types.has("Derived")).toBe(false);
    expect(types.has("Successor")).toBe(false);
  });

  it("layout places center and fits all nodes inside padded viewBox", () => {
    const model = buildEgoGraph("ALG-QUAD", points, edges, 2);
    const layout = layoutEgoGraph(model, points, edges);
    expect(layout.nodes).toHaveLength(model.node_ids.length);
    const center = layout.nodes.find((n) => n.id === "ALG-QUAD");
    expect(center?.role).toBe("center");
    for (const n of layout.nodes) {
      expect(n.x - EGO_NODE_W / 2).toBeGreaterThanOrEqual(EGO_VIEW_PAD - 0.5);
      expect(n.y - EGO_NODE_H / 2).toBeGreaterThanOrEqual(EGO_VIEW_PAD - 0.5);
      expect(n.x + EGO_NODE_W / 2).toBeLessThanOrEqual(
        layout.width - EGO_VIEW_PAD + 0.5,
      );
      expect(n.y + EGO_NODE_H / 2).toBeLessThanOrEqual(
        layout.height - EGO_VIEW_PAD + 0.5,
      );
    }
  });

  it("drillSelectionForNode syncs L1–L4 path", () => {
    const path = drillSelectionForNode("ALG-QUAD-L4-formula", points);
    expect(path).toEqual({
      l1: "ALG",
      l2: "ALG-QUAD",
      l3: "ALG-QUAD-L3-solve",
      leaf: "ALG-QUAD-L4-formula",
    });
  });
});
