import { describe, expect, it } from "vitest";
import {
  EMOTION_STATE_FIELDS,
  EXAM_SCHEDULE_FIELDS,
  FORBIDDEN_SCHEMA_KEYS,
  HOMEWORK_ITEM_FIELDS,
  HOMEWORK_QUEUE_FIELDS,
  KNOWLEDGE_EDGE_FIELDS,
  KNOWLEDGE_POINT_FIELDS,
  KNOWLEDGE_POINT_SKILL_FIELDS,
  LEARNING_EVENT_FIELDS,
  MASTERY_COMPETENCY_FIELDS,
  MASTERY_STATE_FIELDS,
  MISTAKE_FIELDS,
  SCHOOL_CALENDAR_DAY_FIELDS,
  SCHOOL_CALENDAR_FIELDS,
  SKILL_FIELDS,
  STUDENT_PROFILE_FIELDS,
  TWIN_STATE_FIELDS,
} from "@ailos/contracts";
import {
  companionEvents,
  emotionState,
  examSchedules,
  goalPortraitRaw,
  homeworkItems,
  knowledgeEdges,
  knowledgePointSkills,
  knowledgePoints,
  masteryCompetencies,
  masteryStates,
  mistakes,
  schoolCalendar,
  skills,
  studentProfile,
  todayExtras,
  twinState,
} from "../src/mocks/load";
import { loadSchoolContext } from "../src/mocks/load";

function assertExactKeys(record: Record<string, unknown>, fields: readonly string[]) {
  const keys = Object.keys(record).sort();
  const expected = [...fields].sort();
  expect(keys).toEqual(expected);
}

function collectKeysDeep(value: unknown, bag: Set<string>) {
  if (Array.isArray(value)) {
    for (const item of value) collectKeysDeep(item, bag);
    return;
  }
  if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) {
      bag.add(k);
      collectKeysDeep(v, bag);
    }
  }
}

describe("mock keys vs DATABASE_SCHEMA", () => {
  it("student_profile keys match schema §9", () => {
    assertExactKeys(studentProfile, STUDENT_PROFILE_FIELDS);
  });

  it("knowledge_points keys match schema §2", () => {
    for (const kp of knowledgePoints) {
      assertExactKeys(kp, KNOWLEDGE_POINT_FIELDS);
    }
  });

  it("knowledge_edges keys match schema §2", () => {
    for (const edge of knowledgeEdges) {
      assertExactKeys(edge, KNOWLEDGE_EDGE_FIELDS);
    }
  });

  it("mistakes keys match schema §7", () => {
    for (const m of mistakes) {
      assertExactKeys(m, MISTAKE_FIELDS);
    }
  });

  it("twin_state keys match schema §8", () => {
    assertExactKeys(twinState, TWIN_STATE_FIELDS);
  });

  it("emotion_state keys match schema §8", () => {
    assertExactKeys(emotionState, EMOTION_STATE_FIELDS);
  });

  it("mastery_states keys match schema §5", () => {
    for (const row of masteryStates) {
      assertExactKeys(row, MASTERY_STATE_FIELDS);
    }
  });

  it("skills keys match schema §3", () => {
    for (const row of skills) {
      assertExactKeys(row, SKILL_FIELDS);
    }
  });

  it("knowledge_point_skills keys match schema §3 matrix", () => {
    for (const row of knowledgePointSkills) {
      assertExactKeys(row, KNOWLEDGE_POINT_SKILL_FIELDS);
    }
  });

  it("mastery_competencies keys match schema §5 Bloom vector", () => {
    for (const row of masteryCompetencies) {
      assertExactKeys(row, MASTERY_COMPETENCY_FIELDS);
    }
    expect(MASTERY_COMPETENCY_FIELDS).not.toContain("mastery");
  });

  it("companion learning_event keys match schema §1", () => {
    for (const ev of companionEvents) {
      assertExactKeys(ev, LEARNING_EVENT_FIELDS);
    }
  });

  it("school context mocks match SCHOOL_CONTEXT / §10 fields (TP-23)", () => {
    assertExactKeys(schoolCalendar as Record<string, unknown>, SCHOOL_CALENDAR_FIELDS);
    for (const day of schoolCalendar.days) {
      assertExactKeys(day as Record<string, unknown>, SCHOOL_CALENDAR_DAY_FIELDS);
    }
    for (const exam of examSchedules) {
      assertExactKeys(exam as Record<string, unknown>, EXAM_SCHEDULE_FIELDS);
    }
    for (const hw of homeworkItems) {
      assertExactKeys(hw as Record<string, unknown>, HOMEWORK_ITEM_FIELDS);
    }
    const ctx = loadSchoolContext();
    for (const q of ctx.homework_queue) {
      assertExactKeys(q as unknown as Record<string, unknown>, HOMEWORK_QUEUE_FIELDS);
    }
    expect(ctx.class_schedule_sync.status).toBe("architecture_placeholder");
  });
});

describe("TP-00C goal portrait mock", () => {
  it("includes LearningGoal portrait fields without score-gap UI keys", () => {
    const goal = goalPortraitRaw.goal;
    expect(goal.target_school).toBe("深圳中学");
    expect(goal.subject_target_profiles[0].topic_targets[0].l2_id).toBe("ALG-QUAD");
    expect(goal.reference_cutoff).toBeTypeOf("number");
    const bag = new Set<string>();
    collectKeysDeep(goalPortraitRaw, bag);
    expect(bag.has("score_gap")).toBe(false);
    expect(bag.has("mastery_percent")).toBe(false);
    expect(bag.has("points")).toBe(false);
  });

  it("mosaic cells expose verified bloom for green-ramp coloring", () => {
    const cells = goalPortraitRaw.topics[0].cells;
    expect(cells.length).toBeGreaterThanOrEqual(5);
    expect(cells.some((c) => c.verified_highest_bloom === "analyze")).toBe(true);
    expect(cells.some((c) => c.verified_highest_bloom === null)).toBe(true);
    expect(goalPortraitRaw.topics[0].lit_count).toBe(
      cells.filter((c) => c.lit).length,
    );
  });

  it("verified_highest_bloom aligns with mastery_competency Bloom vector (TP-05)", () => {
    const threshold = 0.5;
    const rank: Record<string, number> = {
      recall: 1,
      understand: 2,
      apply: 3,
      analyze: 4,
      evaluate: 5,
      create: 6,
    };
    for (const cell of goalPortraitRaw.topics[0].cells) {
      const rows = masteryCompetencies.filter(
        (r) => r.knowledge_point_id === cell.knowledge_point_id,
      );
      let best: string | null = null;
      let bestRank = 0;
      for (const row of rows) {
        if (row.value < threshold) continue;
        const r = rank[row.bloom_level] ?? 0;
        if (r > bestRank) {
          bestRank = r;
          best = row.bloom_level;
        }
      }
      expect(cell.verified_highest_bloom).toBe(best);
    }
    // AC: same L4 Recall high / Apply low remains independent vector cells.
    const complete = masteryCompetencies.filter(
      (r) => r.knowledge_point_id === "ALG-QUAD-L4-complete-square",
    );
    const byBloom = Object.fromEntries(complete.map((r) => [r.bloom_level, r.value]));
    expect(byBloom.recall).toBeGreaterThan(byBloom.apply);
  });
});

describe("TP-00D panorama layer", () => {
  const AUTHORITATIVE_L1 = ["ALG", "FUN", "GEO", "STP", "MOD", "ZKS"] as const;
  const AUTHORITATIVE_L2_COUNT = 53;

  it("covers all 6 L1 domains and 53 L2 topics from math KG", () => {
    const panorama = goalPortraitRaw.panorama;
    expect(panorama.map((d) => d.l1_id)).toEqual([...AUTHORITATIVE_L1]);
    const l2Ids = panorama.flatMap((d) => d.topics.map((t) => t.l2_id));
    expect(l2Ids).toHaveLength(AUTHORITATIVE_L2_COUNT);
    expect(new Set(l2Ids).size).toBe(AUTHORITATIVE_L2_COUNT);
  });

  it("only ALG-QUAD is expanded; others are pending gray", () => {
    const tiles = goalPortraitRaw.panorama.flatMap((d) => d.topics);
    const expanded = tiles.filter((t) => t.l4_status === "expanded");
    expect(expanded.map((t) => t.l2_id)).toEqual(["ALG-QUAD"]);
    expect(tiles.filter((t) => t.l4_status === "pending")).toHaveLength(52);
    for (const tile of tiles.filter((t) => t.l4_status === "pending")) {
      expect(tile.summary_tone).toBe("none");
      expect(tile.total_count).toBe(0);
    }
  });

  it("includes other-subjects placeholder copy in Chinese", () => {
    expect(goalPortraitRaw.other_subjects_note).toContain("其他学科");
  });

  it("stores parent score config without student gap fields in UI keys", () => {
    const cfg = goalPortraitRaw.parent_score_config;
    expect(cfg.target_school).toBe("深圳中学");
    expect(cfg.total_target).toBe(603);
    expect(cfg.total_full).toBe(630);
    expect(cfg.subject_targets).toHaveLength(9);
    expect(cfg.subject_targets.some((s: { subject_label_zh: string }) => s.subject_label_zh === "数学")).toBe(
      true,
    );
  });
});

describe("TP-00E trial feedback copy", () => {
  it("today extras expose progress disclaimer and weekly summary", () => {
    expect(todayExtras.task_progress.completed).toBe(2);
    expect(todayExtras.task_progress.total).toBe(4);
    expect(todayExtras.task_progress.disclaimer_zh).toContain("不是掌握");
    expect(todayExtras.weekly_summary.newly_lit_skills).toBe(2);
    expect(todayExtras.daily_quotes.length).toBeGreaterThan(0);
  });

  it("companion mock avoids meta coaching phrases", () => {
    const texts = companionEvents.map((e) => String(e.payload.text ?? "")).join(" ");
    expect(texts.includes("打卡")).toBe(false);
    expect(texts.includes("催促")).toBe(false);
    expect(texts.includes("积分")).toBe(false);
  });
});

describe("T-GM1 no gamification keys", () => {
  it("forbids points/badge/checkin/mastery_percent anywhere in mocks", () => {
    const bag = new Set<string>();
    collectKeysDeep(
      {
        studentProfile,
        knowledgePoints,
        knowledgeEdges,
        skills,
        knowledgePointSkills,
        mistakes,
        twinState,
        emotionState,
        masteryStates,
        masteryCompetencies,
        companionEvents,
        goalPortraitRaw,
        todayExtras,
      },
      bag,
    );
    for (const forbidden of FORBIDDEN_SCHEMA_KEYS) {
      expect(bag.has(forbidden)).toBe(false);
    }
  });
});
