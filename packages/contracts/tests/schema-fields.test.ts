import { describe, expect, it } from "vitest";
import {
  BLOOM_COLOR_TONES,
  BLOOM_LEVELS,
  bloomToColorTone,
  EMOTION_STATE_FIELDS,
  FORBIDDEN_SCHEMA_KEYS,
  KNOWLEDGE_POINT_FIELDS,
  KNOWLEDGE_POINT_SKILL_FIELDS,
  MASTERY_COMPETENCY_FIELDS,
  MISTAKE_FIELDS,
  SKILL_FIELDS,
  STUDENT_PROFILE_FIELDS,
  summarizeBloomTone,
  TWIN_STATE_FIELDS,
} from "../src/index";

describe("@ailos/contracts field catalogs", () => {
  it("exposes required schema field lists for mock checks", () => {
    expect(STUDENT_PROFILE_FIELDS).toContain("enabled_subjects");
    expect(KNOWLEDGE_POINT_FIELDS).toContain("level");
    expect(MISTAKE_FIELDS).toContain("kp_ids");
    expect(TWIN_STATE_FIELDS).toContain("drum_constraint_id");
    expect(EMOTION_STATE_FIELDS).toContain("frustration");
    expect(SKILL_FIELDS).toEqual([
      "skill_id",
      "bloom_level",
      "description",
      "subject",
    ]);
    expect(KNOWLEDGE_POINT_SKILL_FIELDS).toEqual([
      "knowledge_point_id",
      "skill_id",
    ]);
    expect(MASTERY_COMPETENCY_FIELDS).toEqual([
      "student_id",
      "knowledge_point_id",
      "bloom_level",
      "value",
    ]);
    expect(MASTERY_COMPETENCY_FIELDS).not.toContain("mastery");
  });

  it("exposes TP-23 school context field catalogs", async () => {
    const {
      EXAM_SCHEDULE_FIELDS,
      HOMEWORK_ITEM_FIELDS,
      HOMEWORK_QUEUE_FIELDS,
      SCHOOL_CALENDAR_FIELDS,
      SCHOOL_CALENDAR_DAY_FIELDS,
    } = await import("../src/index");
    expect(EXAM_SCHEDULE_FIELDS).toEqual(
      expect.arrayContaining(["exam_type", "at", "subjects", "weight"]),
    );
    expect(HOMEWORK_ITEM_FIELDS).toEqual(
      expect.arrayContaining(["photo_refs", "parsed", "content_item_id", "due_at"]),
    );
    expect(HOMEWORK_QUEUE_FIELDS).toEqual(
      expect.arrayContaining(["due_at", "subject", "source_ref", "status"]),
    );
    expect(SCHOOL_CALENDAR_FIELDS).toEqual(["year", "region", "days"]);
    expect(SCHOOL_CALENDAR_DAY_FIELDS).toEqual(["date", "kind", "label"]);
  });

  it("lists gamification bans for T-GM1", () => {
    expect(FORBIDDEN_SCHEMA_KEYS).toEqual(
      expect.arrayContaining(["points", "badges", "checkin", "mastery_percent"]),
    );
  });

  it("exposes TP-10 mastery read overlays without mastery_percent", async () => {
    const { MASTERY_STATE_FIELDS, MASTERY_L2_ROLLUP_FIELDS } = await import(
      "../src/index"
    );
    expect(MASTERY_STATE_FIELDS).toEqual(
      expect.arrayContaining([
        "display_mastery",
        "observation_count",
        "blend_formula_version",
        "evidence_insufficient",
        "p_know",
        "retrievability",
      ]),
    );
    expect(MASTERY_STATE_FIELDS).not.toContain("mastery_percent");
    expect(MASTERY_L2_ROLLUP_FIELDS).toContain("rollup_method");
    expect(MASTERY_L2_ROLLUP_FIELDS).not.toContain("mastery_percent");
  });

  it("exposes Bloom enums for goal portrait (TP-00C)", () => {
    expect(BLOOM_LEVELS).toContain("apply");
    expect(BLOOM_COLOR_TONES).toEqual(["none", "recall", "understand", "apply", "analyze"]);
    expect(bloomToColorTone(null)).toBe("none");
    expect(bloomToColorTone("understand")).toBe("understand");
    expect(bloomToColorTone("create")).toBe("analyze");
  });

  it("summarizeBloomTone picks the highest verified level", () => {
    expect(summarizeBloomTone([null, "recall", "apply"])).toBe("apply");
    expect(summarizeBloomTone([])).toBe("none");
  });

  it("coverageToColorTone follows §7b.6 bands (100% exclusive analyze)", async () => {
    const { coverageToColorTone } = await import("../src/index");
    expect(coverageToColorTone(0, 8)).toBe("none");
    expect(coverageToColorTone(1, 8)).toBe("recall"); // 12.5%
    expect(coverageToColorTone(3, 8)).toBe("understand"); // 37.5%
    expect(coverageToColorTone(5, 8)).toBe("understand"); // 62.5%
    expect(coverageToColorTone(7, 8)).toBe("apply"); // 87.5%
    expect(coverageToColorTone(8, 8)).toBe("analyze"); // 100%
    expect(coverageToColorTone(0, 0)).toBe("none");
    // Explicit boundaries 33/34, 66/67, 99/100
    expect(coverageToColorTone(33, 100)).toBe("recall");
    expect(coverageToColorTone(34, 100)).toBe("understand");
    expect(coverageToColorTone(66, 100)).toBe("understand");
    expect(coverageToColorTone(67, 100)).toBe("apply");
    expect(coverageToColorTone(99, 100)).toBe("apply");
    expect(coverageToColorTone(100, 100)).toBe("analyze");
  });

  it("exposes TP-36 student profile options query shape", async () => {
    const { readFileSync } = await import("node:fs");
    const { fileURLToPath } = await import("node:url");
    const { dirname, join } = await import("node:path");
    const root = dirname(fileURLToPath(import.meta.url));
    const src = readFileSync(join(root, "../src/queries.ts"), "utf8");
    expect(src).toContain("StudentProfileOptionsQuery");
    expect(src).toContain("StudentProfileEnumOption");
    expect(src).toContain("content_packs");
    expect(src).toContain("target_exams");
  });
});
