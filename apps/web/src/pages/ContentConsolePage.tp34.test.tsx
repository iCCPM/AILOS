/** TP-34 — console smart extract controls. */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "../..");

describe("TP-34 smart extract console", () => {
  it("ContentConsolePage exposes smart extract toggle and run", () => {
    const src = readFileSync(
      join(webRoot, "src/pages/ContentConsolePage.tsx"),
      "utf8",
    );
    expect(src).toContain("使用智能采集");
    expect(src).toContain("RunSmartExtract");
    expect(src).toContain("UpdateSiteSourceSmartExtract");
    expect(src).toContain("立即智能采集");
    expect(src).toContain("qa_pass_count");
    expect(src).toContain("token_usage");
    expect(src).toContain("display_name");
    expect(src).toContain("所用模型");
  });
});
