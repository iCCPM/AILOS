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
    expect(page).toContain('"题库"');
    expect(page).toContain('"学生档案"');
    expect(page).toContain('"规划策略"');
    expect(page).toContain("QuestionBankPanel");
  });

  it("题库 panel supports filters hide-answers and attempt summary", () => {
    const panel = readFileSync(
      join(webRoot, "src/pages/QuestionBankPanel.tsx"),
      "utf8",
    );
    expect(panel).toContain("隐藏答案与解析");
    expect(panel).toContain("待入库");
    expect(panel).toContain("已入库");
    expect(panel).toContain("queryQuestionBank");
    expect(panel).toContain("attempt_summary");
    expect(panel).toContain("l1_id");
    expect(panel).toContain("source_layer");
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

  it("TP-38 AI 路由页 shows Collecting 采集抽取 as a configurable capability", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    const labels = readFileSync(join(webRoot, "src/labels.ts"), "utf8");
    expect(labels).toContain('Collecting: "采集抽取"');
    expect(page).toContain('"Collecting"');
    expect(page).toContain("CAPABILITY_DOMAINS");
    expect(page).toContain("选择档案");
    expect(page).toContain("UpdateModelRoute");
    expect(page).toContain("aiCapabilityLabel");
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

  it("TP-36: student profile four enum fields are locked selects (no free text)", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    const labels = readFileSync(join(webRoot, "src/labels.ts"), "utf8");
    const client = readFileSync(join(webRoot, "src/api/client.ts"), "utf8");
    const contracts = readFileSync(
      join(webRoot, "../../packages/contracts/src/queries.ts"),
      "utf8",
    );

    expect(contracts).toContain("StudentProfileOptionsQuery");
    expect(client).toContain("queryStudentProfileOptions");
    expect(page).toContain("queryStudentProfileOptions");
    expect(page).toContain("settings-multiselect");
    expect(page).toContain('type="checkbox"');
    expect(page).toContain("subjectLabel");
    expect(page).toContain("examLabel");
    expect(page).toContain("stageLabel");
    expect(page).toContain("contentPackLabel");
    expect(labels).toContain('Mathematics: "数学"');
    expect(labels).toContain('shenzhen_zhongkao: "深圳中考"');
    expect(labels).toContain('junior_7_9: "初中七至九年级"');
    expect(labels).toContain('sz_junior_math: "深圳初中数学"');

    // Extract student panel: between "学生档案" h2 section and planning section.
    const studentStart = page.indexOf('{section === "student"');
    const planningStart = page.indexOf('{section === "planning"');
    expect(studentStart).toBeGreaterThan(-1);
    expect(planningStart).toBeGreaterThan(studentStart);
    const studentPanel = page.slice(studentStart, planningStart);

    // Four enum fields must not use free-text <input> (weekly_budget number ok).
    expect(studentPanel).not.toMatch(
      /enabled_subjects[\s\S]{0,200}<input(?![^>]*type="checkbox")/,
    );
    expect(studentPanel).not.toMatch(
      /target_exam[\s\S]{0,120}<input/,
    );
    expect(studentPanel).not.toMatch(/stage[\s\S]{0,120}<input(?![^>]*type="number")/);
    expect(studentPanel).not.toMatch(
      /content_packs_enabled[\s\S]{0,200}<input(?![^>]*type="checkbox")/,
    );
    expect(studentPanel).toMatch(/target_exam[\s\S]{0,200}<select/);
    expect(studentPanel).toMatch(/stage[\s\S]{0,200}<select/);
    // Legal fixture values appear as option/checkbox values for echo selection.
    expect(studentPanel).toContain("opt.value");
    expect(studentPanel).toContain("enabled_subjects.includes");
    expect(studentPanel).toContain("content_packs_enabled.includes");
    expect(page).toContain("illegal_values");
  });

  it("TP-45: load failure shows 127.0.0.1 health hint and retry", () => {
    const page = readFileSync(join(webRoot, "src/pages/SettingsPage.tsx"), "utf8");
    expect(page).toContain("formatLoadError");
    expect(page).toContain("Failed to fetch");
    expect(page).toContain("http://127.0.0.1:8000/health");
    expect(page).toContain("重试");
  });
});
