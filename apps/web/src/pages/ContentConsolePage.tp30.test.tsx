/** TP-30 — console manual crawl button; no crawl_policy edit on console. */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "../..");

describe("TP-30 manual crawl trigger", () => {
  it("ContentConsolePage has TriggerCrawlOnce button and keeps policy read-only", () => {
    const src = readFileSync(
      join(webRoot, "src/pages/ContentConsolePage.tsx"),
      "utf8",
    );
    expect(src).toContain("立即采集一轮");
    expect(src).toContain("TriggerCrawlOnce");
    expect(src).toContain("manualRunning");
    expect(src).not.toMatch(/UpdateCrawlPolicy/);
    expect(src).toContain("前往设置中心编辑");
  });
});
