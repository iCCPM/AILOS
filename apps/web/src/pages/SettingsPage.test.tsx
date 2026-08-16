/** TP-28 settings center — sole crawl_policy editor; TP-31 route grouping. */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "../..");

describe("TP-28 settings center", () => {
  it("App routes SettingsPage (not placeholder)", () => {
    const app = readFileSync(join(webRoot, "src/App.tsx"), "utf8");
    expect(app).toContain("SettingsPage");
    expect(app).not.toContain("SettingsPlaceholderPage");
    expect(app).toContain('path="/settings"');
  });

  it("Content console keeps crawl_policy read-only + link to settings", () => {
    const consoleSrc = readFileSync(
      join(webRoot, "src/pages/ContentConsolePage.tsx"),
      "utf8",
    );
    expect(consoleSrc).toContain("前往设置中心编辑");
    expect(consoleSrc).toContain('to="/settings"');
    expect(consoleSrc).toContain("只读");
    // Must not post UpdateCrawlPolicy from console.
    expect(consoleSrc).not.toMatch(/UpdateCrawlPolicy/);
  });

  it("SettingsPage edits four zones including planning + connection test", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("AI 模型路由");
    expect(page).toContain("采集策略");
    expect(page).toContain("学生档案");
    expect(page).toContain("规划策略");
    expect(page).toContain("连接测试");
    expect(page).toContain("UpdateCrawlPolicy");
    expect(page).toContain("UpdateModelRoute");
    expect(page).toContain("UpdateStudentProfile");
    expect(page).toContain("UpdatePlanningPolicy");
    expect(page).toContain("TestModelRoute");
  });

  it("TP-31 groups routes by role and allows adding capability routes", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("groupRoutesByRole");
    expect(page).toContain("新增能力域路由");
    expect(page).toContain("openai_compatible");
    expect(page).toContain("CAPABILITY_DOMAINS");
    expect(page).toContain("能力域 ·");
  });

  it("TP-31 route list shows Chinese role/capability labels from labels.ts", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    const labels = readFileSync(join(webRoot, "src/labels.ts"), "utf8");
    expect(labels).toContain('Teacher: "讲解"');
    expect(labels).toContain('Examiner: "命题"');
    expect(labels).toContain('Companion: "陪伴"');
    expect(labels).toContain('Diagnosing: "诊断"');
    expect(labels).toContain('"OCR Analysis": "识图"');
    expect(page).toContain("aiRoleLabel");
    expect(page).toContain("aiCapabilityLabel");
    expect(page).toContain('from "../labels"');
    // Display layer only — English enums remain for storage/commands.
    expect(page).toContain('"Teacher"');
    expect(page).toContain('"OCR Analysis"');
  });
});
