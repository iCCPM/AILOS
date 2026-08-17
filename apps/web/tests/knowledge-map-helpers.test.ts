import { describe, expect, it } from "vitest";
import { coverageToColorTone } from "@ailos/contracts";
import {
  childrenOf,
  countableLeavesUnder,
  coverageFor,
  structuralLeavesUnder,
} from "../src/pages/knowledgeMapHelpers";
import { loadKnowledgeMap } from "../src/mocks/load";

describe("knowledge map §7b drill helpers", () => {
  const data = loadKnowledgeMap();
  const points = data.knowledge_points;

  it("childrenOf only returns direct children at a level", () => {
    const l2 = childrenOf(points, "ALG", 2);
    expect(l2.every((n) => n.parent_id === "ALG" && n.level === 2)).toBe(true);
    expect(l2.some((n) => n.id === "ALG-QUAD")).toBe(true);
    expect(l2.some((n) => n.level === 3)).toBe(false);
  });

  it("ALG-QUAD countable leaves match subject_target_profiles (8) with 3 lit", () => {
    const leaves = countableLeavesUnder(points, "ALG-QUAD", data.goal_portrait);
    expect(leaves).toHaveLength(8);
    expect(leaves.filter((l) => l.lit)).toHaveLength(3);
    const cov = coverageFor(points, "ALG-QUAD", data.goal_portrait);
    expect(cov).toEqual({
      lit_count: 3,
      total_count: 8,
      tone: coverageToColorTone(3, 8),
    });
    expect(cov.tone).toBe("understand"); // 37.5% → 34–66%
  });

  it("100% coverage maps exclusively to analyze (墨绿)", () => {
    expect(coverageToColorTone(1, 1)).toBe("analyze");
    expect(coverageToColorTone(8, 8)).toBe("analyze");
    expect(coverageToColorTone(7, 8)).toBe("apply"); // 87.5% ≠ 墨绿
  });

  it("coverageToColorTone aggregate boundaries 33/34 66/67 99/100", () => {
    expect(coverageToColorTone(33, 100)).toBe("recall");
    expect(coverageToColorTone(34, 100)).toBe("understand");
    expect(coverageToColorTone(66, 100)).toBe("understand");
    expect(coverageToColorTone(67, 100)).toBe("apply");
    expect(coverageToColorTone(99, 100)).toBe("apply");
    expect(coverageToColorTone(100, 100)).toBe("analyze");
    expect(coverageToColorTone(1, 1)).toBe("analyze"); // 100% exclusive
    expect(coverageToColorTone(2, 3)).toBe("apply"); // ≈66.67% → 67–99
  });

  it("structural L4 under ALG-QUAD includes mixed; countable excludes non-target", () => {
    const structural = structuralLeavesUnder(points, "ALG-QUAD");
    expect(structural.some((n) => n.id === "ALG-QUAD-L4-mixed")).toBe(true);
    const countable = countableLeavesUnder(points, "ALG-QUAD", data.goal_portrait);
    expect(countable.some((l) => l.id === "ALG-QUAD-L4-mixed")).toBe(false);
  });

  it("FUN countable leaves are now L4 after §4b full expansion", () => {
    const leaves = countableLeavesUnder(points, "FUN", data.goal_portrait);
    expect(leaves.length).toBeGreaterThan(0);
    expect(leaves.every((l) => points.find((p) => p.id === l.id)?.level === 4)).toBe(
      true,
    );
    // 尚无 mastery/competency 证据：全部未达标。
    const cov = coverageFor(points, "FUN", data.goal_portrait);
    expect(cov.lit_count).toBe(0);
    expect(cov.tone).toBe("none");
  });

  it("ZKS stays l2_fallback (引用型专题不展开 L4)", () => {
    const leaves = countableLeavesUnder(points, "ZKS", data.goal_portrait);
    expect(leaves.length).toBeGreaterThan(0);
    expect(leaves.every((l) => points.find((p) => p.id === l.id)?.level === 2)).toBe(
      true,
    );
    const cov = coverageFor(points, "ZKS", data.goal_portrait);
    expect(cov.lit_count).toBe(0);
    expect(cov.tone).toBe("none");
  });
});
