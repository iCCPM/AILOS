import { describe, expect, it } from "vitest";
import {
  EMOTION_STATE_FIELDS,
  FORBIDDEN_SCHEMA_KEYS,
  KNOWLEDGE_EDGE_FIELDS,
  KNOWLEDGE_POINT_FIELDS,
  LEARNING_EVENT_FIELDS,
  MASTERY_STATE_FIELDS,
  MISTAKE_FIELDS,
  STUDENT_PROFILE_FIELDS,
  TWIN_STATE_FIELDS,
} from "@ailos/contracts";
import {
  companionEvents,
  emotionState,
  knowledgeEdges,
  knowledgePoints,
  masteryStates,
  mistakes,
  studentProfile,
  twinState,
} from "../src/mocks/load";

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

  it("companion learning_event keys match schema §1", () => {
    for (const ev of companionEvents) {
      assertExactKeys(ev, LEARNING_EVENT_FIELDS);
    }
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
        mistakes,
        twinState,
        emotionState,
        masteryStates,
        companionEvents,
      },
      bag,
    );
    for (const forbidden of FORBIDDEN_SCHEMA_KEYS) {
      expect(bag.has(forbidden)).toBe(false);
    }
  });
});
