import { describe, expect, it } from "vitest";
import {
  EMOTION_STATE_FIELDS,
  FORBIDDEN_SCHEMA_KEYS,
  KNOWLEDGE_POINT_FIELDS,
  MISTAKE_FIELDS,
  STUDENT_PROFILE_FIELDS,
  TWIN_STATE_FIELDS,
} from "../src/index";

describe("@ailos/contracts field catalogs", () => {
  it("exposes required schema field lists for mock checks", () => {
    expect(STUDENT_PROFILE_FIELDS).toContain("enabled_subjects");
    expect(KNOWLEDGE_POINT_FIELDS).toContain("level");
    expect(MISTAKE_FIELDS).toContain("kp_ids");
    expect(TWIN_STATE_FIELDS).toContain("drum_constraint_id");
    expect(EMOTION_STATE_FIELDS).toContain("frustration");
  });

  it("lists gamification bans for T-GM1", () => {
    expect(FORBIDDEN_SCHEMA_KEYS).toEqual(
      expect.arrayContaining(["points", "badges", "checkin", "mastery_percent"]),
    );
  });
});
