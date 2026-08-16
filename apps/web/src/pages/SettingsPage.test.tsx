/** TP-28/31/32 settings center — left nav, profiles, nearby feedback. */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "../..");

describe("TP-28/32 settings center", () => {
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
    expect(consoleSrc).not.toMatch(/UpdateCrawlPolicy/);
  });

  it("TP-32 left nav lists five sections", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("settings-nav");
    expect(page).toContain("settings-layout");
    expect(page).toContain('"大模型"');
    expect(page).toContain('"AI 路由"');
    expect(page).toContain('"采集策略"');
    expect(page).toContain('"学生档案"');
    expect(page).toContain('"规划策略"');
  });

  it("TP-32 大模型 panel upserts profiles + TestModelProfile", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("UpsertModelProfile");
    expect(page).toContain("DeleteModelProfile");
    expect(page).toContain("TestModelProfile");
    expect(page).toContain("ListProviderModels");
    expect(page).toContain("获取模型列表");
    expect(page).toContain("保存档案");
    expect(page).toContain("连接测试");
  });

  it("TP-32 AI 路由 binds profile_ref via dropdown", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("UpdateModelRoute");
    expect(page).toContain("profile_ref");
    expect(page).toContain("选择档案");
    expect(page).toContain("model_profiles.map");
    expect(page).toContain("新增能力域路由");
    expect(page).toContain("groupRoutesByRole");
    expect(page).toContain("CAPABILITY_DOMAINS");
  });

  it("TP-32 feedback is nearby (settings-feedback), not page-top status", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("settings-feedback");
    expect(page).toContain("Feedback near=");
    expect(page).toContain("profile-test");
    expect(page).toContain("profile-save");
    // Must not park a global top-of-page status banner.
    expect(page).not.toMatch(/\{status \? <p className="muted">\{status\}<\/p> : null\}/);
  });

  it("TP-31/32 route list shows Chinese role/capability labels from labels.ts", () => {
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
    expect(page).toContain('"Teacher"');
    expect(page).toContain('"OCR Analysis"');
  });

  it("connection test does not market stub mode as live success", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("未真实拨测");
    expect(page).toContain("成功（真实拨测）");
    expect(page).toContain("deepseek");
    expect(page).toContain("kimi");
    expect(page).toContain("opencode");
  });

  it("TP-35: settings panels use Chinese labels (no bare English field labels)", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    const labels = readFileSync(join(webRoot, "src/labels.ts"), "utf8");

    expect(labels).toContain("SETTINGS_FIELD_ZH");
    expect(labels).toContain('provider: "厂商（provider）"');
    expect(labels).toContain('model_id: "模型 ID（model_id）"');
    expect(labels).toContain('endpoint: "接口地址（endpoint）"');
    expect(labels).toContain('api_key: "API 密钥（api_key）"');
    expect(labels).toContain('max_concurrent: "最大并发（max_concurrent）"');
    expect(labels).toContain(
      'request_interval_seconds: "请求间隔秒数（request_interval_seconds）"',
    );
    expect(labels).toContain('max_urls_per_run: "每轮最大 URL 数（max_urls_per_run）"');
    expect(labels).toContain('enabled_subjects: "启用学科（enabled_subjects）"');
    expect(labels).toContain('target_exam: "目标考试（target_exam）"');
    expect(labels).toContain(
      'weekly_budget_minutes: "每周预算分钟（weekly_budget_minutes）"',
    );
    expect(labels).toContain(
      'exam_priority_hours: "考试优先窗口小时（exam_priority_hours）"',
    );
    expect(labels).toContain(
      'homework_due_hours: "作业到期窗口小时（homework_due_hours）"',
    );
    expect(labels).toContain('fetcher_mode: "抓取模式（fetcher_mode）"');
    expect(labels).toContain('stub: "桩模式（stub）"');
    expect(labels).toContain('httpx: "HTTP 抓取（httpx）"');
    expect(page).toContain("settingsFieldLabel");
    expect(page).toContain("fetcherModeLabel");
    expect(page).toContain("settingsBoolLabel");
    expect(page).toContain('from "../labels"');

    const bareLabelKeys = [
      "provider",
      "model_id",
      "endpoint",
      "api_key",
      "max_concurrent",
      "request_interval_seconds",
      "max_urls_per_run",
      "enabled_subjects",
      "target_exam",
      "weekly_budget_minutes",
      "exam_priority_hours",
      "homework_due_hours",
      "fetcher_mode",
      "enabled",
      "stage",
      "content_packs_enabled",
      "idle start",
      "idle end",
      "idle label",
    ];
    for (const key of bareLabelKeys) {
      // Bare English must not be the sole label text child.
      expect(page).not.toMatch(
        new RegExp(`<label>\\s*\\n\\s*${key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\n`),
      );
      expect(page).not.toMatch(
        new RegExp(
          `<label>\\s*${key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*(?:（|\\n|<)`,
        ),
      );
    }
  });
});
