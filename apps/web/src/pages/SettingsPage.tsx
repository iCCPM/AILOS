/**
 * TP-28 / TP-31 / TP-32 Settings Center — left-nav layout.
 *
 * Panels: 大模型 / AI 路由 / 采集策略 / 学生档案 / 规划策略.
 * Feedback is shown next to the triggering control (never page-top only).
 */

import { useEffect, useMemo, useState } from "react";
import type {
  AppSettingsQuery,
  ModelProfile,
  ModelRoute,
  StudentProfileOptionsQuery,
  UpdateCrawlPolicyCommand,
  UpdateModelRouteCommand,
  UpdatePlanningPolicyCommand,
  UpdateStudentProfileCommand,
  UpsertModelProfileCommand,
} from "@ailos/contracts";
import { postCommand, queryAppSettings, queryStudentProfileOptions } from "../api/client";
import {
  aiCapabilityLabel,
  aiRoleLabel,
  contentPackLabel,
  examLabel,
  fetcherModeLabel,
  settingsBoolLabel,
  settingsFieldLabel,
  stageLabel,
  subjectLabel,
} from "../labels";
import { QuestionBankPanel } from "./QuestionBankPanel";

const STUDENT_A = "11111111-1111-4111-8111-111111111111";

type SettingsSection =
  | "profiles"
  | "routes"
  | "crawl"
  | "student"
  | "planning"
  | "bank";

const NAV_ITEMS: { id: SettingsSection; label: string }[] = [
  { id: "profiles", label: "大模型" },
  { id: "routes", label: "AI 路由" },
  { id: "crawl", label: "采集策略" },
  { id: "bank", label: "题库" },
  { id: "student", label: "学生档案" },
  { id: "planning", label: "规划策略" },
];

/** Constitution personas — display order (AI_ARCHITECTURE §2). */
const ROLE_ORDER = [
  "Teacher",
  "Coach",
  "Examiner",
  "Planner",
  "Companion",
  "Psychologist",
] as const;

/** Phase 0.6 capability domains — English enum for storage; UI via labels.ts. */
const CAPABILITY_DOMAINS = [
  "Diagnosing",
  "Reviewing",
  "Generating",
  "Curating",
  "OCR Analysis",
  "Collecting",
] as const;

function routeKey(route: Pick<ModelRoute, "role" | "capability">): string {
  return `${route.role}|${route.capability ?? ""}`;
}

function groupRoutesByRole(routes: ModelRoute[]) {
  const byRole = new Map<string, ModelRoute[]>();
  for (const route of routes) {
    const list = byRole.get(route.role) ?? [];
    list.push(route);
    byRole.set(route.role, list);
  }
  const orderedRoles = [
    ...ROLE_ORDER.filter((role) => byRole.has(role)),
    ...[...byRole.keys()].filter(
      (role) => !(ROLE_ORDER as readonly string[]).includes(role),
    ),
  ];
  return orderedRoles.map((role) => ({
    role,
    routes: (byRole.get(role) ?? []).slice().sort((a, b) => {
      const ac = a.capability ?? "";
      const bc = b.capability ?? "";
      return ac.localeCompare(bc);
    }),
  }));
}

function formatProbeStatus(payload: {
  ok?: boolean;
  mode?: string;
  detail?: string;
  error_category?: string;
  http_status?: number;
  latency_ms?: number;
} | undefined, fallback: string): string {
  const mode = payload?.mode;
  const ok = payload?.ok;
  if (mode === "stub") {
    return (
      `连接测试：未真实拨测（当前为桩模式 stub）· ${String(payload?.detail ?? fallback)}。` +
      `要将真实大模型生效，请在「大模型」页把${settingsFieldLabel("provider")}设为 deepseek / kimi / opencode 等实际厂商，` +
      `并填写${settingsFieldLabel("endpoint")}与${settingsFieldLabel("api_key")}。`
    );
  }
  const parts = [
    ok === false ? "失败" : "成功（真实拨测）",
    mode ? `模式=${mode}` : null,
    payload?.error_category ? `类别=${payload.error_category}` : null,
    payload?.http_status != null ? `HTTP ${payload.http_status}` : null,
    payload?.latency_ms != null ? `${payload.latency_ms}ms` : null,
    String(payload?.detail ?? fallback),
  ].filter(Boolean);
  return `连接测试：${parts.join(" · ")}`;
}

type NearbyFeedback = { key: string; text: string; error?: boolean };

export function SettingsPage() {
  const [section, setSection] = useState<SettingsSection>("profiles");
  const [data, setData] = useState<AppSettingsQuery | null>(null);
  const [profileOptions, setProfileOptions] =
    useState<StudentProfileOptionsQuery | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<NearbyFeedback | null>(null);

  const [selectedProfileId, setSelectedProfileId] = useState<string | null>(null);
  const [profileDraft, setProfileDraft] = useState({
    display_name: "",
    provider: "stub",
    model_id: "stub-model:v1",
    endpoint: "",
    api_key: "",
  });
  const [modelOptions, setModelOptions] = useState<string[]>([]);
  const [listingModels, setListingModels] = useState(false);

  const [routeChoices, setRouteChoices] = useState<Record<string, string>>({});
  const [addCapability, setAddCapability] = useState<string>(CAPABILITY_DOMAINS[0]);
  const [addRole, setAddRole] = useState<string>(ROLE_ORDER[0]);

  const [crawlDraft, setCrawlDraft] = useState({
    max_concurrent: 1,
    request_interval_seconds: 5,
    max_urls_per_run: 20,
    enabled: true,
    idle_start: "02:00",
    idle_end: "06:00",
    idle_label: "night_idle",
    fetcher_mode: "stub" as "stub" | "httpx",
  });
  const [studentDraft, setStudentDraft] = useState({
    enabled_subjects: [] as string[],
    target_exam: "shenzhen_zhongkao",
    stage: "junior_7_9",
    content_packs_enabled: [] as string[],
    weekly_budget_minutes: "600",
  });
  const [planningDraft, setPlanningDraft] = useState({
    exam_priority_hours: "48",
    homework_due_hours: "24",
  });

  const groupedRoutes = useMemo(
    () => (data ? groupRoutesByRole(data.model_routes) : []),
    [data],
  );

  const selectedProfile: ModelProfile | null = useMemo(() => {
    if (!data || !selectedProfileId) return null;
    return data.model_profiles.find((p) => p.profile_id === selectedProfileId) ?? null;
  }, [data, selectedProfileId]);

  const missingCapabilities = useMemo(() => {
    if (!data) return [...CAPABILITY_DOMAINS];
    const existing = new Set(
      data.model_routes
        .filter((r) => r.role === addRole && r.capability)
        .map((r) => r.capability as string),
    );
    return CAPABILITY_DOMAINS.filter((c) => !existing.has(c));
  }, [data, addRole]);

  function note(key: string, text: string, isError = false) {
    setFeedback({ key, text, error: isError });
  }

  async function reload(preferProfileId?: string) {
    const [q, opts] = await Promise.all([
      queryAppSettings(STUDENT_A),
      queryStudentProfileOptions(),
    ]);
    setData(q);
    setProfileOptions(opts);
    const choices: Record<string, string> = {};
    for (const r of q.model_routes) {
      choices[routeKey(r)] = r.profile_ref ?? "";
    }
    setRouteChoices(choices);

    const preferred =
      (preferProfileId
        ? q.model_profiles.find((p) => p.profile_id === preferProfileId)
        : null) ??
      (selectedProfileId
        ? q.model_profiles.find((p) => p.profile_id === selectedProfileId)
        : null) ??
      q.model_profiles[0] ??
      null;
    setSelectedProfileId(preferred?.profile_id ?? null);
    if (preferred) {
      setProfileDraft({
        display_name: preferred.display_name,
        provider: preferred.provider,
        model_id: preferred.model_id,
        endpoint: preferred.endpoint ?? "",
        api_key: "",
      });
    }

    const idle = q.idle_windows[0];
    setCrawlDraft({
      max_concurrent: q.crawl_policy.max_concurrent,
      request_interval_seconds: q.crawl_policy.request_interval_seconds,
      max_urls_per_run: q.crawl_policy.max_urls_per_run,
      enabled: q.crawl_policy.enabled,
      idle_start: idle?.start ?? "02:00",
      idle_end: idle?.end ?? "06:00",
      idle_label: idle?.label ?? "night_idle",
      fetcher_mode: q.fetcher_mode,
    });
    setStudentDraft({
      enabled_subjects: [...q.student_profile.enabled_subjects],
      target_exam: q.student_profile.target_exam,
      stage: q.student_profile.stage,
      content_packs_enabled: [...q.student_profile.content_packs_enabled],
      weekly_budget_minutes: String(q.time_budget.weekly_budget_minutes ?? 600),
    });
    setPlanningDraft({
      exam_priority_hours: String(q.planning_policy.exam_priority_hours),
      homework_due_hours: String(q.planning_policy.homework_due_hours),
    });
  }

  function formatLoadError(message: string): string {
    if (
      message === "Failed to fetch" ||
      message.includes("NetworkError") ||
      message.includes("Network request failed")
    ) {
      return (
        "无法连接后端（Failed to fetch）。请确认 API 已启动（打开 " +
        "http://127.0.0.1:8000/health 应返回 ok），然后刷新本页。"
      );
    }
    return message;
  }

  useEffect(() => {
    void reload().catch((e: Error) => setError(formatLoadError(e.message)));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount once
  }, []);

  function pickProfile(profile: ModelProfile) {
    setSelectedProfileId(profile.profile_id);
    setProfileDraft({
      display_name: profile.display_name,
      provider: profile.provider,
      model_id: profile.model_id,
      endpoint: profile.endpoint ?? "",
      api_key: "",
    });
    setModelOptions(profile.model_id ? [profile.model_id] : []);
  }

  function startNewProfile() {
    setSelectedProfileId(null);
    setModelOptions([]);
    setProfileDraft({
      display_name: "新模型",
      provider: "deepseek",
      model_id: "",
      endpoint: "https://api.deepseek.com",
      api_key: "",
    });
  }

  async function fetchModelIds(opts?: { silent?: boolean }) {
    const endpoint = profileDraft.endpoint.trim();
    if (!endpoint) {
      if (!opts?.silent) {
        note("profile-models", `请先填写${settingsFieldLabel("endpoint")}`, true);
      }
      return;
    }
    if (profileDraft.provider.trim().toLowerCase() === "stub") {
      setModelOptions(["stub-model:v1"]);
      setProfileDraft((d) => ({
        ...d,
        model_id: d.model_id || "stub-model:v1",
      }));
      if (!opts?.silent) {
        note("profile-models", "桩模式（stub）：已填入 stub-model:v1");
      }
      return;
    }
    setListingModels(true);
    try {
      const res = await postCommand({
        command_type: "ListProviderModels",
        endpoint,
        api_key: profileDraft.api_key || null,
        profile_id: selectedProfileId,
        provider: profileDraft.provider,
      });
      const payload = res.payload as
        | {
            ok?: boolean;
            mode?: string;
            model_ids?: string[];
            detail?: string;
          }
        | undefined;
      const ids = payload?.model_ids ?? [];
      if (res.status === "error" || payload?.ok === false) {
        note(
          "profile-models",
          `获取模型列表失败：${String(payload?.detail ?? res.detail)}`,
          true,
        );
        return;
      }
      if (payload?.mode === "stub") {
        note(
          "profile-models",
          ids.length
            ? `CI/桩模式：${ids.join(", ")}`
            : `当前为桩/CI 模式，未真实拉取模型列表（运行时填${settingsFieldLabel("endpoint")}与密钥后可拉取）`,
        );
        if (ids.length) setModelOptions(ids);
        return;
      }
      setModelOptions(ids);
      if (ids.length === 0) {
        note(
          "profile-models",
          `厂商返回空列表，请手动输入${settingsFieldLabel("model_id")}`,
          true,
        );
        return;
      }
      setProfileDraft((d) => ({
        ...d,
        model_id: ids.includes(d.model_id) ? d.model_id : ids[0],
      }));
      note("profile-models", `已获取 ${ids.length} 个模型，请从下拉选择`);
    } catch (e) {
      note(
        "profile-models",
        `获取模型列表失败：${e instanceof Error ? e.message : String(e)}`,
        true,
      );
    } finally {
      setListingModels(false);
    }
  }

  async function saveProfile() {
    const body: UpsertModelProfileCommand = {
      command_type: "UpsertModelProfile",
      profile_id: selectedProfileId,
      display_name: profileDraft.display_name,
      provider: profileDraft.provider,
      model_id: profileDraft.model_id,
      endpoint: profileDraft.endpoint || null,
      api_key: profileDraft.api_key || null,
    };
    const res = await postCommand(body);
    if (res.status === "error") {
      note("profile-save", `保存失败：${res.detail}`, true);
      return;
    }
    const pid = (res.payload as { profile_id?: string } | undefined)?.profile_id;
    note("profile-save", "档案已保存（下一次 AI 调用生效）");
    await reload(pid);
  }

  async function testProfile() {
    if (!selectedProfileId) {
      note("profile-test", "请先保存档案再测试", true);
      return;
    }
    const res = await postCommand({
      command_type: "TestModelProfile",
      profile_id: selectedProfileId,
    });
    const payload = res.payload as
      | {
          ok?: boolean;
          mode?: string;
          detail?: string;
          error_category?: string;
          http_status?: number;
          latency_ms?: number;
        }
      | undefined;
    note("profile-test", formatProbeStatus(payload, res.detail));
  }

  async function deleteProfile() {
    if (!selectedProfileId) return;
    const res = await postCommand({
      command_type: "DeleteModelProfile",
      profile_id: selectedProfileId,
    });
    if (res.status === "error") {
      note("profile-delete", `删除失败：${res.detail}`, true);
      return;
    }
    note("profile-delete", "档案已删除");
    setSelectedProfileId(null);
    await reload();
  }

  async function saveRoute(route: ModelRoute) {
    const key = routeKey(route);
    const profile_ref = routeChoices[key];
    if (!profile_ref) {
      note(`route-${key}`, "请选择档案", true);
      return;
    }
    const body: UpdateModelRouteCommand = {
      command_type: "UpdateModelRoute",
      role: route.role,
      capability: route.capability,
      profile_ref,
    };
    const res = await postCommand(body);
    if (res.status === "error") {
      note(`route-${key}`, `保存失败：${res.detail}`, true);
      return;
    }
    note(`route-${key}`, "路由已保存（下一次 AI 调用走所选档案）");
    await reload();
  }

  async function addCapabilityRoute() {
    if (!addCapability || !data) return;
    const defaultProfile =
      data.model_profiles.find((p) => p.profile_id === "profile-stub-default") ??
      data.model_profiles[0];
    if (!defaultProfile) {
      note("route-add", "请先在「大模型」页创建档案", true);
      return;
    }
    const body: UpdateModelRouteCommand = {
      command_type: "UpdateModelRoute",
      role: addRole,
      capability: addCapability,
      profile_ref: defaultProfile.profile_id,
    };
    const res = await postCommand(body);
    if (res.status === "error") {
      note("route-add", `新增失败：${res.detail}`, true);
      return;
    }
    note(
      "route-add",
      `已为 ${aiRoleLabel(addRole)} 新增能力域：${aiCapabilityLabel(addCapability)}`,
    );
    await reload();
  }

  async function saveCrawl() {
    const body: UpdateCrawlPolicyCommand = {
      command_type: "UpdateCrawlPolicy",
      max_concurrent: Number(crawlDraft.max_concurrent),
      request_interval_seconds: Number(crawlDraft.request_interval_seconds),
      max_urls_per_run: Number(crawlDraft.max_urls_per_run),
      enabled: crawlDraft.enabled,
      idle_windows: [
        {
          start: crawlDraft.idle_start,
          end: crawlDraft.idle_end,
          label: crawlDraft.idle_label,
        },
      ],
      fetcher_mode: crawlDraft.fetcher_mode,
    };
    await postCommand(body);
    note("crawl-save", "采集策略已保存（设置中心为唯一编辑入口）");
    await reload();
  }

  async function saveStudent() {
    const body: UpdateStudentProfileCommand = {
      command_type: "UpdateStudentProfile",
      student_id: STUDENT_A,
      enabled_subjects: studentDraft.enabled_subjects,
      target_exam: studentDraft.target_exam,
      stage: studentDraft.stage,
      content_packs_enabled: studentDraft.content_packs_enabled,
      weekly_budget_minutes: Number(studentDraft.weekly_budget_minutes),
    };
    const res = await postCommand(body);
    if (res.status === "error") {
      const payload = res.payload as
        | { field?: string; illegal_values?: string[] }
        | undefined;
      const field = payload?.field ? settingsFieldLabel(payload.field) : "学生档案";
      const bad = (payload?.illegal_values ?? []).join(", ");
      note(
        "student-save",
        bad
          ? `保存失败：${field} 含非法值 ${bad}`
          : `保存失败：${res.detail}`,
        true,
      );
      return;
    }
    note("student-save", "学生档案已更新（启用配置仅经学生档案 student_profile）");
    await reload();
  }

  function toggleMulti(
    field: "enabled_subjects" | "content_packs_enabled",
    value: string,
    checked: boolean,
  ) {
    setStudentDraft((d) => {
      const cur = new Set(d[field]);
      if (checked) cur.add(value);
      else cur.delete(value);
      return { ...d, [field]: [...cur].sort() };
    });
  }

  async function savePlanning() {
    const body: UpdatePlanningPolicyCommand = {
      command_type: "UpdatePlanningPolicy",
      exam_priority_hours: Number(planningDraft.exam_priority_hours),
      homework_due_hours: Number(planningDraft.homework_due_hours),
    };
    await postCommand(body);
    note("planning-save", "规划策略已保存（下一次 Planning 生效）");
    await reload();
  }

  function Feedback({ near }: { near: string }) {
    if (!feedback || feedback.key !== near) return null;
    return (
      <p className={feedback.error ? "settings-feedback error" : "settings-feedback"}>
        {feedback.text}
      </p>
    );
  }

  if (error) {
    return (
      <section className="page">
        <h1>设置中心</h1>
        <p className="muted">加载失败：{error}</p>
        <p>
          <button
            type="button"
            onClick={() => {
              setError(null);
              void reload().catch((e: Error) =>
                setError(formatLoadError(e.message)),
              );
            }}
          >
            重试
          </button>
        </p>
      </section>
    );
  }

  if (!data) {
    return (
      <section className="page">
        <h1>设置中心</h1>
        <p className="muted">加载中…</p>
      </section>
    );
  }

  return (
    <section className="page">
      <h1>设置中心</h1>
      <p className="lead">
        模型配一次、各功能选用；配置为基础设施，不写领域事件。
      </p>

      <div className="settings-layout">
        <nav className="settings-nav" aria-label="设置分区">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={
                section === item.id
                  ? "settings-nav-item active"
                  : "settings-nav-item"
              }
              onClick={() => setSection(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="settings-panel">
          {section === "profiles" ? (
            <section className="panel soft">
              <h2>大模型</h2>
              <p className="muted">
                配置可复用的模型档案。{settingsFieldLabel("provider")}填实际厂商（deepseek /
                kimi / opencode 等）；填写{settingsFieldLabel("endpoint")}与
                {settingsFieldLabel("api_key")}
                后会自动拉取模型列表供下拉选择；线路走 OpenAI 兼容 Chat Completions。
              </p>
              <ul className="crawl-windows">
                {data.model_profiles.map((p) => (
                  <li key={p.profile_id}>
                    <button
                      type="button"
                      className="btn ghost tiny"
                      onClick={() => pickProfile(p)}
                    >
                      {p.display_name} — {p.provider}/{p.model_id}
                      {p.api_key_masked ? ` · 密钥 ${p.api_key_masked}` : ""}
                    </button>
                  </li>
                ))}
              </ul>
              <div className="btn-row">
                <button type="button" className="btn" onClick={startNewProfile}>
                  新建档案
                </button>
              </div>
              <div className="settings-form">
                <p className="muted">
                  {selectedProfile
                    ? `编辑：${selectedProfile.display_name}`
                    : "新建档案（保存后生成 id）"}
                </p>
                <label>
                  {settingsFieldLabel("display_name")}
                  <input
                    value={profileDraft.display_name}
                    onChange={(e) =>
                      setProfileDraft({ ...profileDraft, display_name: e.target.value })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("provider")}（实际厂商，非协议名）
                  <input
                    value={profileDraft.provider}
                    onChange={(e) =>
                      setProfileDraft({ ...profileDraft, provider: e.target.value })
                    }
                    placeholder="stub | deepseek | kimi | opencode"
                    list="ailos-provider-suggestions"
                  />
                  <datalist id="ailos-provider-suggestions">
                    <option value="stub" />
                    <option value="deepseek" />
                    <option value="kimi" />
                    <option value="moonshot" />
                    <option value="opencode" />
                    <option value="opencode_go" />
                    <option value="openai" />
                    <option value="qwen" />
                  </datalist>
                </label>
                <label>
                  {settingsFieldLabel("endpoint")}
                  <input
                    value={profileDraft.endpoint}
                    onChange={(e) =>
                      setProfileDraft({ ...profileDraft, endpoint: e.target.value })
                    }
                    onBlur={() => {
                      if (profileDraft.endpoint.trim()) {
                        void fetchModelIds({ silent: false });
                      }
                    }}
                    placeholder="https://opencode.ai/zen/go/v1 或完整 …/chat/completions"
                  />
                </label>
                <label>
                  {settingsFieldLabel("api_key")}（本地存储，回显脱敏）
                  <input
                    type="password"
                    value={profileDraft.api_key}
                    onChange={(e) =>
                      setProfileDraft({ ...profileDraft, api_key: e.target.value })
                    }
                    onBlur={() => {
                      if (
                        profileDraft.endpoint.trim() &&
                        (profileDraft.api_key.trim() || selectedProfileId)
                      ) {
                        void fetchModelIds({ silent: false });
                      }
                    }}
                    placeholder="不修改请留空（已保存档案可复用）"
                  />
                </label>
                <label>
                  {settingsFieldLabel("model_id")}
                  {modelOptions.length > 0 ? (
                    <select
                      value={profileDraft.model_id}
                      onChange={(e) =>
                        setProfileDraft({
                          ...profileDraft,
                          model_id: e.target.value,
                        })
                      }
                    >
                      <option value="" disabled>
                        — 选择模型 —
                      </option>
                      {(modelOptions.includes(profileDraft.model_id) ||
                      !profileDraft.model_id
                        ? modelOptions
                        : [profileDraft.model_id, ...modelOptions]
                      ).map((id) => (
                        <option key={id} value={id}>
                          {id}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      value={profileDraft.model_id}
                      onChange={(e) =>
                        setProfileDraft({ ...profileDraft, model_id: e.target.value })
                      }
                      placeholder={`填写${settingsFieldLabel("endpoint")}与密钥后自动拉取，或手动输入`}
                    />
                  )}
                </label>
                {modelOptions.length > 0 ? (
                  <label>
                    或手动输入{settingsFieldLabel("model_id")}
                    <input
                      value={
                        modelOptions.includes(profileDraft.model_id)
                          ? ""
                          : profileDraft.model_id
                      }
                      onChange={(e) =>
                        setProfileDraft({
                          ...profileDraft,
                          model_id: e.target.value,
                        })
                      }
                      placeholder="列表没有时在此填写"
                    />
                  </label>
                ) : null}
                <div className="btn-row">
                  <button
                    type="button"
                    className="btn"
                    disabled={listingModels}
                    onClick={() => void fetchModelIds()}
                  >
                    {listingModels ? "获取中…" : "获取模型列表"}
                  </button>
                </div>
                <Feedback near="profile-models" />
                <div className="btn-row">
                  <button
                    type="button"
                    className="btn primary"
                    onClick={() => void saveProfile()}
                  >
                    保存档案
                  </button>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void testProfile()}
                  >
                    连接测试
                  </button>
                  {selectedProfileId ? (
                    <button
                      type="button"
                      className="btn"
                      onClick={() => void deleteProfile()}
                    >
                      删除档案
                    </button>
                  ) : null}
                </div>
                <Feedback near="profile-save" />
                <Feedback near="profile-test" />
                <Feedback near="profile-delete" />
              </div>
            </section>
          ) : null}

          {section === "routes" ? (
            <section className="panel soft">
              <h2>AI 路由</h2>
              <p className="muted">
                每个角色 × 能力域一行，下拉选择「大模型」页已配档案。改后下一次 AI
                调用生效。
              </p>
              <div className="route-groups">
                {groupedRoutes.map((group) => (
                  <div key={group.role} className="route-group">
                    <h3 className="route-group-title">{aiRoleLabel(group.role)}</h3>
                    <ul className="route-bind-list">
                      {group.routes.map((r) => {
                        const key = routeKey(r);
                        return (
                          <li key={key} className="route-bind-row">
                            <span className="route-bind-label">
                              {r.capability
                                ? `能力域 · ${aiCapabilityLabel(r.capability)}`
                                : `对话 · ${aiCapabilityLabel(null)}`}
                            </span>
                            <select
                              value={routeChoices[key] ?? ""}
                              onChange={(e) =>
                                setRouteChoices({
                                  ...routeChoices,
                                  [key]: e.target.value,
                                })
                              }
                              aria-label={`为 ${aiRoleLabel(r.role)} 选择档案`}
                            >
                              <option value="">— 选择档案 —</option>
                              {data.model_profiles.map((p) => (
                                <option key={p.profile_id} value={p.profile_id}>
                                  {p.display_name}
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              className="btn primary tiny"
                              onClick={() => void saveRoute(r)}
                            >
                              保存
                            </button>
                            <Feedback near={`route-${key}`} />
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ))}
              </div>
              {missingCapabilities.length > 0 ? (
                <div className="btn-row" style={{ marginTop: "0.75rem" }}>
                  <label>
                    角色
                    <select
                      value={addRole}
                      onChange={(e) => setAddRole(e.target.value)}
                    >
                      {ROLE_ORDER.map((role) => (
                        <option key={role} value={role}>
                          {aiRoleLabel(role)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    新增能力域路由
                    <select
                      value={
                        missingCapabilities.includes(
                          addCapability as (typeof CAPABILITY_DOMAINS)[number],
                        )
                          ? addCapability
                          : missingCapabilities[0]
                      }
                      onChange={(e) => setAddCapability(e.target.value)}
                    >
                      {missingCapabilities.map((c) => (
                        <option key={c} value={c}>
                          {aiCapabilityLabel(c)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void addCapabilityRoute()}
                  >
                    新增能力域路由
                  </button>
                </div>
              ) : (
                <p className="muted">所选角色已覆盖全部能力域路由。</p>
              )}
              <Feedback near="route-add" />
            </section>
          ) : null}

          {section === "crawl" ? (
            <section className="panel soft">
              <h2>采集策略</h2>
              <p className="muted">
                采集策略（crawl_policy）+ 空闲窗 + 抓取模式 — 唯一编辑入口（控制台只读）。
              </p>
              <div className="settings-form">
                <label>
                  {settingsFieldLabel("max_concurrent")}
                  <input
                    type="number"
                    value={crawlDraft.max_concurrent}
                    onChange={(e) =>
                      setCrawlDraft({
                        ...crawlDraft,
                        max_concurrent: Number(e.target.value),
                      })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("request_interval_seconds")}
                  <input
                    type="number"
                    value={crawlDraft.request_interval_seconds}
                    onChange={(e) =>
                      setCrawlDraft({
                        ...crawlDraft,
                        request_interval_seconds: Number(e.target.value),
                      })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("max_urls_per_run")}
                  <input
                    type="number"
                    value={crawlDraft.max_urls_per_run}
                    onChange={(e) =>
                      setCrawlDraft({
                        ...crawlDraft,
                        max_urls_per_run: Number(e.target.value),
                      })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("enabled")}
                  <select
                    value={crawlDraft.enabled ? "true" : "false"}
                    onChange={(e) =>
                      setCrawlDraft({
                        ...crawlDraft,
                        enabled: e.target.value === "true",
                      })
                    }
                  >
                    <option value="true">{settingsBoolLabel(true)}</option>
                    <option value="false">{settingsBoolLabel(false)}</option>
                  </select>
                </label>
                <label>
                  {settingsFieldLabel("idle_start")}
                  <input
                    value={crawlDraft.idle_start}
                    onChange={(e) =>
                      setCrawlDraft({ ...crawlDraft, idle_start: e.target.value })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("idle_end")}
                  <input
                    value={crawlDraft.idle_end}
                    onChange={(e) =>
                      setCrawlDraft({ ...crawlDraft, idle_end: e.target.value })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("idle_label")}
                  <input
                    value={crawlDraft.idle_label}
                    onChange={(e) =>
                      setCrawlDraft({ ...crawlDraft, idle_label: e.target.value })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("fetcher_mode")}
                  <select
                    value={crawlDraft.fetcher_mode}
                    onChange={(e) =>
                      setCrawlDraft({
                        ...crawlDraft,
                        fetcher_mode: e.target.value as "stub" | "httpx",
                      })
                    }
                  >
                    <option value="stub">{fetcherModeLabel("stub")}</option>
                    <option value="httpx">{fetcherModeLabel("httpx")}</option>
                  </select>
                </label>
                <button
                  type="button"
                  className="btn primary"
                  onClick={() => void saveCrawl()}
                >
                  保存采集策略
                </button>
                <Feedback near="crawl-save" />
              </div>
            </section>
          ) : null}

          {section === "bank" ? <QuestionBankPanel /> : null}

          {section === "student" ? (
            <section className="panel soft">
              <h2>学生档案</h2>
              <p className="muted">
                {settingsFieldLabel("enabled_subjects")} /
                {settingsFieldLabel("target_exam")} / 时间预算 — 启用只经学生档案（Amendment
                002 A1）。选项锁定为领域枚举，禁止自由文本。
              </p>
              <div className="settings-form">
                <fieldset className="settings-multiselect">
                  <legend>{settingsFieldLabel("enabled_subjects")}</legend>
                  {(profileOptions?.subjects ?? []).map((opt) => (
                    <label key={opt.value} className="settings-check">
                      <input
                        type="checkbox"
                        checked={studentDraft.enabled_subjects.includes(opt.value)}
                        onChange={(e) =>
                          toggleMulti(
                            "enabled_subjects",
                            opt.value,
                            e.target.checked,
                          )
                        }
                      />
                      {subjectLabel(opt.value)}
                    </label>
                  ))}
                </fieldset>
                <label>
                  {settingsFieldLabel("target_exam")}
                  <select
                    value={studentDraft.target_exam}
                    onChange={(e) =>
                      setStudentDraft({
                        ...studentDraft,
                        target_exam: e.target.value,
                      })
                    }
                  >
                    {(profileOptions?.target_exams ?? []).map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {examLabel(opt.value)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {settingsFieldLabel("stage")}
                  <select
                    value={studentDraft.stage}
                    onChange={(e) =>
                      setStudentDraft({ ...studentDraft, stage: e.target.value })
                    }
                  >
                    {(profileOptions?.stages ?? []).map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {stageLabel(opt.value)}
                      </option>
                    ))}
                  </select>
                </label>
                <fieldset className="settings-multiselect">
                  <legend>{settingsFieldLabel("content_packs_enabled")}</legend>
                  {(profileOptions?.content_packs ?? []).map((opt) => (
                    <label key={opt.value} className="settings-check">
                      <input
                        type="checkbox"
                        checked={studentDraft.content_packs_enabled.includes(
                          opt.value,
                        )}
                        onChange={(e) =>
                          toggleMulti(
                            "content_packs_enabled",
                            opt.value,
                            e.target.checked,
                          )
                        }
                      />
                      {contentPackLabel(opt.value)}
                    </label>
                  ))}
                </fieldset>
                <label>
                  {settingsFieldLabel("weekly_budget_minutes")}
                  <input
                    type="number"
                    value={studentDraft.weekly_budget_minutes}
                    onChange={(e) =>
                      setStudentDraft({
                        ...studentDraft,
                        weekly_budget_minutes: e.target.value,
                      })
                    }
                  />
                </label>
                <button
                  type="button"
                  className="btn primary"
                  onClick={() => void saveStudent()}
                >
                  保存学生档案
                </button>
                <Feedback near="student-save" />
              </div>
            </section>
          ) : null}

          {section === "planning" ? (
            <section className="panel soft">
              <h2>规划策略</h2>
              <p className="muted">
                考试优先窗口 / 作业到期窗口（小时）；改后下一次 Planning 生效。
              </p>
              <div className="settings-form">
                <label>
                  {settingsFieldLabel("exam_priority_hours")}
                  <input
                    type="number"
                    value={planningDraft.exam_priority_hours}
                    onChange={(e) =>
                      setPlanningDraft({
                        ...planningDraft,
                        exam_priority_hours: e.target.value,
                      })
                    }
                  />
                </label>
                <label>
                  {settingsFieldLabel("homework_due_hours")}
                  <input
                    type="number"
                    value={planningDraft.homework_due_hours}
                    onChange={(e) =>
                      setPlanningDraft({
                        ...planningDraft,
                        homework_due_hours: e.target.value,
                      })
                    }
                  />
                </label>
                <button
                  type="button"
                  className="btn primary"
                  onClick={() => void savePlanning()}
                >
                  保存规划策略
                </button>
                <Feedback near="planning-save" />
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </section>
  );
}
