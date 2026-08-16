/**
 * TP-28 / TP-31 Settings Center — sole editor for crawl_policy / AI routes /
 * student_profile / planning windows. Console remains read-only.
 *
 * TP-31: routes grouped by role with capability labels; add capability-domain
 * route for the same role via upsert.
 */

import { useEffect, useMemo, useState } from "react";
import type {
  AppSettingsQuery,
  ModelRoute,
  UpdateCrawlPolicyCommand,
  UpdateModelRouteCommand,
  UpdatePlanningPolicyCommand,
  UpdateStudentProfileCommand,
} from "@ailos/contracts";
import { postCommand, queryAppSettings } from "../api/client";
import { aiCapabilityLabel, aiRoleLabel } from "../labels";

const STUDENT_A = "11111111-1111-4111-8111-111111111111";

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

export function SettingsPage() {
  const [data, setData] = useState<AppSettingsQuery | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [selectedRoute, setSelectedRoute] = useState<ModelRoute | null>(null);
  const [addCapability, setAddCapability] = useState<string>(CAPABILITY_DOMAINS[0]);
  const [routeDraft, setRouteDraft] = useState({
    provider: "stub",
    model_id: "stub-model:v1",
    endpoint: "",
    api_key: "",
  });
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
  const [profileDraft, setProfileDraft] = useState({
    enabled_subjects: "Mathematics",
    target_exam: "shenzhen_zhongkao",
    stage: "junior_7_9",
    content_packs_enabled: "sz_junior_math",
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

  const missingCapabilities = useMemo(() => {
    if (!selectedRoute || !data) return [...CAPABILITY_DOMAINS];
    const existing = new Set(
      data.model_routes
        .filter((r) => r.role === selectedRoute.role && r.capability)
        .map((r) => r.capability as string),
    );
    return CAPABILITY_DOMAINS.filter((c) => !existing.has(c));
  }, [data, selectedRoute]);

  async function reload(preferKey?: string) {
    const q = await queryAppSettings(STUDENT_A);
    setData(q);
    const preferred =
      (preferKey
        ? q.model_routes.find((r) => routeKey(r) === preferKey)
        : null) ??
      (selectedRoute
        ? q.model_routes.find((r) => routeKey(r) === routeKey(selectedRoute))
        : null) ??
      q.model_routes[0] ??
      null;
    setSelectedRoute(preferred);
    if (preferred) {
      setRouteDraft({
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
    setProfileDraft({
      enabled_subjects: q.student_profile.enabled_subjects.join(", "),
      target_exam: q.student_profile.target_exam,
      stage: q.student_profile.stage,
      content_packs_enabled: q.student_profile.content_packs_enabled.join(", "),
      weekly_budget_minutes: String(
        q.time_budget.weekly_budget_minutes ?? 600,
      ),
    });
    setPlanningDraft({
      exam_priority_hours: String(q.planning_policy.exam_priority_hours),
      homework_due_hours: String(q.planning_policy.homework_due_hours),
    });
  }

  useEffect(() => {
    void reload().catch((e: Error) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount once
  }, []);

  function pickRoute(route: ModelRoute) {
    setSelectedRoute(route);
    setRouteDraft({
      provider: route.provider,
      model_id: route.model_id,
      endpoint: route.endpoint ?? "",
      api_key: "",
    });
  }

  async function saveRoute() {
    if (!selectedRoute) return;
    setStatus(null);
    const body: UpdateModelRouteCommand = {
      command_type: "UpdateModelRoute",
      role: selectedRoute.role,
      capability: selectedRoute.capability,
      provider: routeDraft.provider,
      model_id: routeDraft.model_id,
      endpoint: routeDraft.endpoint || null,
      api_key: routeDraft.api_key || null,
    };
    await postCommand(body);
    setStatus("模型路由已保存（下一次 AI 调用生效）");
    await reload(routeKey(selectedRoute));
  }

  async function addCapabilityRoute() {
    if (!selectedRoute || !addCapability) return;
    setStatus(null);
    const body: UpdateModelRouteCommand = {
      command_type: "UpdateModelRoute",
      role: selectedRoute.role,
      capability: addCapability,
      provider: "stub",
      model_id: "stub-model:v1",
      endpoint: null,
      api_key: null,
    };
    await postCommand(body);
    const key = `${selectedRoute.role}|${addCapability}`;
    setStatus(
      `已为 ${aiRoleLabel(selectedRoute.role)} 新增能力域路由：${aiCapabilityLabel(addCapability)}`,
    );
    await reload(key);
  }

  async function testRoute() {
    if (!selectedRoute) return;
    setStatus(null);
    const res = await postCommand({
      command_type: "TestModelRoute",
      role: selectedRoute.role,
      capability: selectedRoute.capability,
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
    const ok = payload?.ok;
    const parts = [
      ok === false ? "失败" : "成功",
      payload?.mode ? `mode=${payload.mode}` : null,
      payload?.error_category ? `category=${payload.error_category}` : null,
      payload?.http_status != null ? `HTTP ${payload.http_status}` : null,
      payload?.latency_ms != null ? `${payload.latency_ms}ms` : null,
      String(payload?.detail ?? res.detail),
    ].filter(Boolean);
    setStatus(`连接测试：${parts.join(" · ")}`);
  }

  async function saveCrawl() {
    setStatus(null);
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
    setStatus("采集策略已保存（设置中心为唯一编辑入口）");
    await reload();
  }

  async function saveProfile() {
    setStatus(null);
    const body: UpdateStudentProfileCommand = {
      command_type: "UpdateStudentProfile",
      student_id: STUDENT_A,
      enabled_subjects: profileDraft.enabled_subjects
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      target_exam: profileDraft.target_exam,
      stage: profileDraft.stage,
      content_packs_enabled: profileDraft.content_packs_enabled
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      weekly_budget_minutes: Number(profileDraft.weekly_budget_minutes),
    };
    await postCommand(body);
    setStatus("学生档案已更新（启用配置仅经 student_profile）");
    await reload();
  }

  async function savePlanning() {
    setStatus(null);
    const body: UpdatePlanningPolicyCommand = {
      command_type: "UpdatePlanningPolicy",
      exam_priority_hours: Number(planningDraft.exam_priority_hours),
      homework_due_hours: Number(planningDraft.homework_due_hours),
    };
    await postCommand(body);
    setStatus("规划策略已保存（下一次 Planning 生效）");
    await reload();
  }

  if (error) {
    return (
      <section className="page">
        <h1>设置中心</h1>
        <p className="muted">加载失败：{error}</p>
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
        统一管理 AI 模型路由、采集策略、学生档案与规划窗口。配置为基础设施，不写领域事件。
      </p>
      {status ? <p className="muted">{status}</p> : null}

      <section className="panel soft">
        <h2>AI 模型路由</h2>
        <p className="muted">
          按角色分组（× 能力域）。默认 stub；provider=
          <code>openai_compatible</code> 时走真实 Chat Completions（CI 仍
          force_stub，零外网）。
        </p>
        <div className="route-groups">
          {groupedRoutes.map((group) => (
            <div key={group.role} className="route-group">
              <h3 className="route-group-title">{aiRoleLabel(group.role)}</h3>
              <ul className="crawl-windows">
                {group.routes.map((r) => (
                  <li key={routeKey(r)}>
                    <button
                      type="button"
                      className="btn ghost tiny"
                      onClick={() => pickRoute(r)}
                    >
                      {r.capability
                        ? `能力域 · ${aiCapabilityLabel(r.capability)}`
                        : `对话 · ${aiCapabilityLabel(null)}`}{" "}
                      — {r.provider}/{r.model_id}
                      {r.api_key_masked ? ` · key ${r.api_key_masked}` : ""}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        {selectedRoute ? (
          <div className="settings-form">
            <p className="muted">
              编辑：{aiRoleLabel(selectedRoute.role)}
              {" / "}
              {aiCapabilityLabel(selectedRoute.capability)}
            </p>
            <label>
              provider
              <input
                value={routeDraft.provider}
                onChange={(e) => setRouteDraft({ ...routeDraft, provider: e.target.value })}
                placeholder="stub | openai_compatible"
              />
            </label>
            <label>
              model_id
              <input
                value={routeDraft.model_id}
                onChange={(e) => setRouteDraft({ ...routeDraft, model_id: e.target.value })}
              />
            </label>
            <label>
              endpoint
              <input
                value={routeDraft.endpoint}
                onChange={(e) => setRouteDraft({ ...routeDraft, endpoint: e.target.value })}
                placeholder="https://api.deepseek.com"
              />
            </label>
            <label>
              api_key（本地存储，回显脱敏）
              <input
                type="password"
                value={routeDraft.api_key}
                onChange={(e) => setRouteDraft({ ...routeDraft, api_key: e.target.value })}
                placeholder="不修改请留空"
              />
            </label>
            <div className="btn-row">
              <button type="button" className="btn primary" onClick={() => void saveRoute()}>
                保存路由
              </button>
              <button type="button" className="btn" onClick={() => void testRoute()}>
                连接测试
              </button>
            </div>
            {missingCapabilities.length > 0 ? (
              <div className="btn-row" style={{ marginTop: "0.75rem" }}>
                <label>
                  为 {aiRoleLabel(selectedRoute.role)} 新增能力域路由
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
              <p className="muted">该角色已覆盖全部能力域路由。</p>
            )}
          </div>
        ) : null}
      </section>

      <section className="panel soft">
        <h2>采集策略</h2>
        <p className="muted">crawl_policy + 空闲窗 + fetcher 模式 — 唯一编辑入口（控制台只读）。</p>
        <div className="settings-form">
          <label>
            max_concurrent
            <input
              type="number"
              value={crawlDraft.max_concurrent}
              onChange={(e) =>
                setCrawlDraft({ ...crawlDraft, max_concurrent: Number(e.target.value) })
              }
            />
          </label>
          <label>
            request_interval_seconds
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
            max_urls_per_run
            <input
              type="number"
              value={crawlDraft.max_urls_per_run}
              onChange={(e) =>
                setCrawlDraft({ ...crawlDraft, max_urls_per_run: Number(e.target.value) })
              }
            />
          </label>
          <label>
            enabled
            <select
              value={crawlDraft.enabled ? "true" : "false"}
              onChange={(e) =>
                setCrawlDraft({ ...crawlDraft, enabled: e.target.value === "true" })
              }
            >
              <option value="true">true</option>
              <option value="false">false</option>
            </select>
          </label>
          <label>
            idle start
            <input
              value={crawlDraft.idle_start}
              onChange={(e) => setCrawlDraft({ ...crawlDraft, idle_start: e.target.value })}
            />
          </label>
          <label>
            idle end
            <input
              value={crawlDraft.idle_end}
              onChange={(e) => setCrawlDraft({ ...crawlDraft, idle_end: e.target.value })}
            />
          </label>
          <label>
            idle label
            <input
              value={crawlDraft.idle_label}
              onChange={(e) => setCrawlDraft({ ...crawlDraft, idle_label: e.target.value })}
            />
          </label>
          <label>
            fetcher_mode
            <select
              value={crawlDraft.fetcher_mode}
              onChange={(e) =>
                setCrawlDraft({
                  ...crawlDraft,
                  fetcher_mode: e.target.value as "stub" | "httpx",
                })
              }
            >
              <option value="stub">stub</option>
              <option value="httpx">httpx</option>
            </select>
          </label>
          <button type="button" className="btn primary" onClick={() => void saveCrawl()}>
            保存采集策略
          </button>
        </div>
      </section>

      <section className="panel soft">
        <h2>学生档案</h2>
        <p className="muted">
          enabled_subjects / target_exam / 时间预算 — 启用只经 student_profile（Amendment 002 A1）。
        </p>
        <div className="settings-form">
          <label>
            enabled_subjects（逗号分隔）
            <input
              value={profileDraft.enabled_subjects}
              onChange={(e) =>
                setProfileDraft({ ...profileDraft, enabled_subjects: e.target.value })
              }
            />
          </label>
          <label>
            target_exam
            <input
              value={profileDraft.target_exam}
              onChange={(e) =>
                setProfileDraft({ ...profileDraft, target_exam: e.target.value })
              }
            />
          </label>
          <label>
            stage
            <input
              value={profileDraft.stage}
              onChange={(e) => setProfileDraft({ ...profileDraft, stage: e.target.value })}
            />
          </label>
          <label>
            content_packs_enabled
            <input
              value={profileDraft.content_packs_enabled}
              onChange={(e) =>
                setProfileDraft({
                  ...profileDraft,
                  content_packs_enabled: e.target.value,
                })
              }
            />
          </label>
          <label>
            weekly_budget_minutes
            <input
              type="number"
              value={profileDraft.weekly_budget_minutes}
              onChange={(e) =>
                setProfileDraft({
                  ...profileDraft,
                  weekly_budget_minutes: e.target.value,
                })
              }
            />
          </label>
          <button type="button" className="btn primary" onClick={() => void saveProfile()}>
            保存学生档案
          </button>
        </div>
      </section>

      <section className="panel soft">
        <h2>规划策略</h2>
        <p className="muted">考试优先窗口 / 作业到期窗口（小时）；改后下一次 Planning 生效。</p>
        <div className="settings-form">
          <label>
            exam_priority_hours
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
            homework_due_hours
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
          <button type="button" className="btn primary" onClick={() => void savePlanning()}>
            保存规划策略
          </button>
        </div>
      </section>
    </section>
  );
}
