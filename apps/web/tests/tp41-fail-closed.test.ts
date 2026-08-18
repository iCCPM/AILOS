import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const here = path.dirname(fileURLToPath(import.meta.url));
const todaySrc = readFileSync(
  path.resolve(here, "../src/pages/TodayPage.tsx"),
  "utf8",
);

describe("TP-41 student write path fail closed", () => {
  it("does not pretend local drafts succeeded", () => {
    expect(todaySrc).not.toContain("已记下「开始这一步」（本地草稿）");
    expect(todaySrc).not.toContain("本地草稿已记下");
    expect(todaySrc).toContain("后端不可用，无法设定目标、开始或提交");
    expect(todaySrc).toContain("disabled={!apiLive");
    expect(todaySrc).toContain("CreateAndActivateGoal");
    expect(todaySrc).toContain("SubmitNextActionAnswer");
  });
});
