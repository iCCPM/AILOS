import { describe, expect, it } from "vitest";
import { health } from "../src/index";

describe("web smoke", () => {
  it("reports ok without domain imports", () => {
    expect(health()).toEqual({ status: "ok", app: "AILOS" });
  });

  it("does not declare gamification surface", () => {
    const forbidden = ["points", "badge", "checkin", "check-in"];
    const surface = Object.keys(health()).join(" ").toLowerCase();
    for (const word of forbidden) {
      expect(surface.includes(word)).toBe(false);
    }
  });
});
