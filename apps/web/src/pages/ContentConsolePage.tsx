import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import type {
  AddSiteSourceCommand,
  ConfirmDiscoveredSiteSourceCommand,
  ContentProgressQuery,
  ContentSourcesQuery,
  CrawlSchedulerStatus,
  DiscoverSiteSourcesCommand,
  CrawlIdleWindow,
  CrawlPolicy,
  DiscoveredSiteCandidate,
  IngestContentPasteCommand,
  PageDataSource,
  RemoveSiteSourceCommand,
  SetCrawlSchedulerEnabledCommand,
  UpdateSiteSourceSmartExtractCommand,
  RunSmartExtractCommand,
  SiteDiscoveryQuery,
  SiteSource,
  TriggerCrawlOnceCommand,
  CrawlRunSummary,
} from "@ailos/contracts";
import {
  postCommand,
  queryContentProgress,
  queryContentSources,
  queryCrawlScheduler,
  querySiteDiscovery,
} from "../api/client";
import { SourceBadge } from "../components/SourceBadge";

/** TP-26/27 Content 采集控制台 — domain + HTTP wired; no pending content TPs. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const DRAFT_KEY = "ailos.content.site_drafts";

type LocalDraft = { name: string; base_url: string; notes: string };

function loadDrafts(): LocalDraft[] {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as LocalDraft[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveDrafts(drafts: LocalDraft[]) {
  localStorage.setItem(DRAFT_KEY, JSON.stringify(drafts));
}

function emptySources(): ContentSourcesQuery {
  return {
    site_sources: [],
    crawl_policy: {
      max_concurrent: 1,
      request_interval_seconds: 5,
      max_urls_per_run: 20,
      enabled: true,
    },
    idle_windows: [{ start: "02:00", end: "06:00", label: "night_idle" }],
  };
}

function emptyProgress(): ContentProgressQuery {
  return {
    site_source_count: 0,
    item_count: 0,
    by_pipeline_status: {},
    by_item_kind: {},
    by_subject: {},
    recent_fetch_logs: [],
  };
}

function parseHm(value: string): { h: number; m: number } {
  const [h, m] = value.split(":").map((x) => Number(x));
  return { h: h || 0, m: m || 0 };
}

function nextIdleCountdown(windows: CrawlIdleWindow[], now = new Date()): string {
  if (windows.length === 0) return "未配置空闲窗";
  const minsNow = now.getHours() * 60 + now.getMinutes();
  let best: number | null = null;
  for (const w of windows) {
    const start = parseHm(w.start);
    const end = parseHm(w.end);
    const startMin = start.h * 60 + start.m;
    const endMin = end.h * 60 + end.m;
    const inWindow =
      startMin === endMin
        ? true
        : startMin < endMin
          ? minsNow >= startMin && minsNow < endMin
          : minsNow >= startMin || minsNow < endMin;
    if (inWindow) return "当前处于空闲窗内";
    let delta = startMin - minsNow;
    if (delta <= 0) delta += 24 * 60;
    if (best === null || delta < best) best = delta;
  }
  if (best === null) return "—";
  const h = Math.floor(best / 60);
  const m = best % 60;
  return h > 0 ? `${h} 小时 ${m} 分后` : `${m} 分钟后`;
}

function DistBar({
  title,
  data,
}: {
  title: string;
  data: Record<string, number>;
}) {
  const entries = Object.entries(data);
  const total = entries.reduce((s, [, n]) => s + n, 0) || 1;
  return (
    <div className="crawl-dist">
      <h3>{title}</h3>
      {entries.length === 0 ? (
        <p className="muted">暂无数据</p>
      ) : (
        <ul>
          {entries.map(([key, n]) => (
            <li key={key}>
              <div className="crawl-dist-label">
                <span>{key}</span>
                <span>{n}</span>
              </div>
              <div className="crawl-dist-track" aria-hidden>
                <div
                  className="crawl-dist-fill"
                  style={{ width: `${Math.max(4, (n / total) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ContentConsolePage() {
  const [sources, setSources] = useState<ContentSourcesQuery>(emptySources);
  const [progress, setProgress] = useState<ContentProgressQuery>(emptyProgress);
  const [discovery, setDiscovery] = useState<SiteDiscoveryQuery>({
    candidates: [],
    provider: "stub",
  });
  const [scheduler, setScheduler] = useState<CrawlSchedulerStatus>({
    enabled: false,
    last_started_at: null,
    last_finished_at: null,
    last_status: "idle",
    last_fetch_count: 0,
    last_ingest_count: 0,
    last_error: null,
    tick_seconds: 30,
  });
  const [name, setName] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [discoverQuery, setDiscoverQuery] = useState("初中数学公开题");
  const [pasteText, setPasteText] = useState("");
  const [pasteUrl, setPasteUrl] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [apiLive, setApiLive] = useState(false);
  const [drafts, setDrafts] = useState<LocalDraft[]>(() => loadDrafts());
  const [tick, setTick] = useState(0);
  const [manualRunning, setManualRunning] = useState(false);
  const [manualSummary, setManualSummary] = useState<CrawlRunSummary | null>(null);
  const [smartRunningId, setSmartRunningId] = useState<string | null>(null);
  const [smartSummary, setSmartSummary] = useState<{
    status?: string;
    profile_id?: string;
    display_name?: string;
    provider?: string;
    extracted_count?: number;
    ingested_count?: number;
    qa_pass_count?: number;
    token_usage?: { total_tokens?: number };
    abandon_reason?: string | null;
    detail?: string | null;
    errors?: { detail?: string; message?: string }[];
  } | null>(null);

  const countdown = useMemo(
    () => nextIdleCountdown(sources.idle_windows),
    [sources.idle_windows, tick],
  );

  async function refreshAll() {
    const [src, prog, disc, sched] = await Promise.all([
      queryContentSources(),
      queryContentProgress(40),
      querySiteDiscovery(),
      queryCrawlScheduler(),
    ]);
    setSources(src);
    setProgress(prog);
    setDiscovery(disc);
    setScheduler(sched.scheduler);
    setApiLive(true);
    setNotice(null);
  }

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        await refreshAll();
      } catch {
        if (cancelled) return;
        setApiLive(false);
        setNotice("后端暂不可用，站点增删将写入本地草稿；启动 apps/api 后刷新即可接线。");
      }
    })();
    const id = window.setInterval(() => setTick((t) => t + 1), 30_000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, []);

  async function onAddSource(event: FormEvent) {
    event.preventDefault();
    const trimmedName = name.trim();
    const trimmedUrl = baseUrl.trim();
    if (!trimmedName || !trimmedUrl) return;

    const command: AddSiteSourceCommand = {
      command_type: "AddSiteSource",
      name: trimmedName,
      base_url: trimmedUrl,
      notes: notes.trim() || null,
    };

    if (!apiLive) {
      const next = [...drafts, { name: trimmedName, base_url: trimmedUrl, notes: notes.trim() }];
      setDrafts(next);
      saveDrafts(next);
      setNotice("API 不可达，已保存到本地草稿。");
      setName("");
      setBaseUrl("");
      setNotes("");
      return;
    }

    try {
      await postCommand(command);
      setName("");
      setBaseUrl("");
      setNotes("");
      await refreshAll();
      setNotice("站点源已添加。");
    } catch (err) {
      const next = [...drafts, { name: trimmedName, base_url: trimmedUrl, notes: notes.trim() }];
      setDrafts(next);
      saveDrafts(next);
      setApiLive(false);
      setNotice(
        `写入失败，已兜底到本地草稿：${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  async function onToggleSmart(site: SiteSource) {
    if (!apiLive) {
      setNotice("API 不可达，无法切换智能采集。");
      return;
    }
    const command: UpdateSiteSourceSmartExtractCommand = {
      command_type: "UpdateSiteSourceSmartExtract",
      site_source_id: site.id,
      smart_extract: !Boolean(site.smart_extract),
    };
    try {
      await postCommand(command);
      await refreshAll();
      setNotice(
        site.smart_extract ? `已关闭智能采集：${site.name}` : `已开启智能采集：${site.name}`,
      );
    } catch (err) {
      setNotice(`切换失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onRunSmart(site: SiteSource) {
    if (!apiLive) {
      setNotice("API 不可达，无法智能采集。");
      return;
    }
    if (!site.smart_extract) {
      setNotice("请先开启该站点的「使用智能采集」。");
      return;
    }
    const command: RunSmartExtractCommand = {
      command_type: "RunSmartExtract",
      site_source_id: site.id,
    };
    setSmartRunningId(site.id);
    try {
      const res = await postCommand(command);
      const summary = (res.payload ?? null) as typeof smartSummary;
      setSmartSummary(summary);
      await refreshAll();
      if (res.status === "error") {
        setNotice(
          `智能采集失败（${res.detail}）：${
            typeof summary?.detail === "string" ? summary.detail : res.detail
          }`,
        );
      } else {
        setNotice(
          `智能采集完成：${summary?.display_name ?? "未选档案"}，抽取 ${summary?.extracted_count ?? 0}，入库 ${summary?.ingested_count ?? 0}，QA 通过 ${summary?.qa_pass_count ?? 0}（待 Review），token ${summary?.token_usage?.total_tokens ?? 0}`,
        );
      }
    } catch (err) {
      setNotice(`智能采集失败：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setSmartRunningId(null);
    }
  }

  async function onRemove(site: SiteSource) {
    const command: RemoveSiteSourceCommand = {
      command_type: "RemoveSiteSource",
      site_source_id: site.id,
    };
    if (!apiLive) {
      setNotice("API 不可达，无法删除远端站点源。");
      return;
    }
    try {
      await postCommand(command);
      await refreshAll();
      setNotice(`已删除 ${site.name}`);
    } catch (err) {
      setNotice(`删除失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onDiscover(event: FormEvent) {
    event.preventDefault();
    const q = discoverQuery.trim();
    if (!q) return;
    const command: DiscoverSiteSourcesCommand = {
      command_type: "DiscoverSiteSources",
      query: q,
      limit: 5,
    };
    if (!apiLive) {
      setNotice("API 不可达，无法发现候选（本地草稿不含发现缓冲）。");
      void command;
      return;
    }
    try {
      const res = await postCommand(command);
      await refreshAll();
      if (res.status === "error") {
        const detail = res.detail || "search_error";
        const msg =
          typeof res.payload?.error === "string"
            ? res.payload.error
            : "站点发现失败";
        setNotice(`发现失败（${detail}）：${msg}`);
        return;
      }
      setNotice("已写入发现候选；未确认前不会进入站点源注册表。");
    } catch (err) {
      setNotice(`发现失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onConfirm(candidate: DiscoveredSiteCandidate) {
    const command: ConfirmDiscoveredSiteSourceCommand = {
      command_type: "ConfirmDiscoveredSiteSource",
      discovery_id: candidate.id,
    };
    if (!apiLive) {
      setNotice("API 不可达，无法确认候选。");
      return;
    }
    try {
      await postCommand(command);
      await refreshAll();
      setNotice(`已确认并注册：${candidate.name}`);
    } catch (err) {
      setNotice(`确认失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onToggleScheduler() {
    const command: SetCrawlSchedulerEnabledCommand = {
      command_type: "SetCrawlSchedulerEnabled",
      enabled: !scheduler.enabled,
    };
    if (!apiLive) {
      setNotice("API 不可达，无法切换调度环。");
      return;
    }
    try {
      await postCommand(command);
      await refreshAll();
      setNotice(scheduler.enabled ? "已停止自动采集。" : "已启动自动采集。");
    } catch (err) {
      setNotice(`调度切换失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async function onTriggerCrawlOnce() {
    if (!apiLive) {
      setNotice("API 不可达，无法立即采集。请确认 apps/api 已启动后刷新。");
      return;
    }
    const command: TriggerCrawlOnceCommand = { command_type: "TriggerCrawlOnce" };
    setManualRunning(true);
    setManualSummary(null);
    try {
      const res = await postCommand(command);
      const summary = (res.payload ?? null) as CrawlRunSummary | null;
      setManualSummary(summary);
      await refreshAll();
      if (summary) {
        setNotice(
          `本轮采集完成：抓取 ${summary.fetch_count}，入库 ${summary.ingest_count}` +
            (summary.error_count ? `，错误 ${summary.error_count}` : "") +
            "。",
        );
      } else {
        setNotice("本轮采集已触发。");
      }
    } catch (err) {
      setApiLive(false);
      setNotice(
        `立即采集失败（API 不可达或执行错误）：${
          err instanceof Error ? err.message : String(err)
        }`,
      );
    } finally {
      setManualRunning(false);
    }
  }

  async function onPasteIngest(event: FormEvent) {
    event.preventDefault();
    const text = pasteText.trim();
    if (!text) return;
    const command: IngestContentPasteCommand = {
      command_type: "IngestContentPaste",
      text,
      source_url: pasteUrl.trim() || null,
      source_layer: "internet",
    };
    if (!apiLive) {
      setNotice("API 不可达，无法粘贴入库。");
      return;
    }
    try {
      await postCommand(command);
      setPasteText("");
      setPasteUrl("");
      await refreshAll();
      setNotice("已粘贴入库（ingested，未 Review 不可选题）。");
    } catch (err) {
      setNotice(`粘贴入库失败：${err instanceof Error ? err.message : String(err)}`);
    }
  }

  function clearDraft(index: number) {
    const next = drafts.filter((_, i) => i !== index);
    setDrafts(next);
    saveDrafts(next);
  }

  const policy: CrawlPolicy = sources.crawl_policy;

  return (
    <section className="page crawl-console">
      <SourceBadge source={source} />
      <h1>采集控制台</h1>
      <p className="lead">
        管理站点源、确认发现候选、查看空闲窗计划与入库进度。数字均来自 Query，无积分或徽章。
      </p>

      <div className="crawl-kpi panel hero-panel">
        <p className="eyebrow">关键计数</p>
        <dl className="meta-grid">
          <div>
            <dt>站点源</dt>
            <dd>{progress.site_source_count}</dd>
          </div>
          <div>
            <dt>内容条目</dt>
            <dd>{progress.item_count}</dd>
          </div>
          <div>
            <dt>抓取日志（近窗）</dt>
            <dd>{progress.recent_fetch_logs.length}</dd>
          </div>
          <div>
            <dt>下次空闲窗</dt>
            <dd>{countdown}</dd>
          </div>
        </dl>
      </div>

      <div className="crawl-grid">
        <section className="panel">
          <h2>站点源</h2>
          <form className="crawl-form" onSubmit={onAddSource}>
            <label>
              名称
              <input value={name} onChange={(e) => setName(e.target.value)} required />
            </label>
            <label>
              Base URL
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="https://…"
                required
              />
            </label>
            <label>
              备注
              <input value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
            <button type="submit" className="btn primary">
              添加站点源
            </button>
          </form>
          <ul className="crawl-list">
            {sources.site_sources.map((s) => (
              <li key={s.id}>
                <div>
                  <strong>{s.name}</strong>
                  <p className="muted">{s.base_url}</p>
                  <p className="muted">
                    智能采集：{s.smart_extract ? "开" : "关"}
                  </p>
                </div>
                <div className="btn-row">
                  <button
                    type="button"
                    className="btn ghost"
                    onClick={() => onToggleSmart(s)}
                  >
                    {s.smart_extract ? "关闭智能采集" : "使用智能采集"}
                  </button>
                  <button
                    type="button"
                    className="btn primary"
                    disabled={!s.smart_extract || smartRunningId === s.id}
                    onClick={() => onRunSmart(s)}
                  >
                    {smartRunningId === s.id ? "抽取中…" : "立即智能采集"}
                  </button>
                  <button type="button" className="btn ghost" onClick={() => onRemove(s)}>
                    删除
                  </button>
                </div>
              </li>
            ))}
          </ul>
          {smartSummary ? (
            <div className="crawl-manual-summary">
              <h3>最近智能采集</h3>
              <dl className="meta-grid">
                <div>
                  <dt>状态</dt>
                  <dd>{smartSummary.status ?? "—"}</dd>
                </div>
                <div>
                  <dt>所用模型</dt>
                  <dd>{smartSummary.display_name ?? smartSummary.profile_id ?? "—"}</dd>
                </div>
                <div>
                  <dt>抽取 / 入库</dt>
                  <dd>
                    {smartSummary.extracted_count ?? 0} / {smartSummary.ingested_count ?? 0}
                  </dd>
                </div>
                <div>
                  <dt>QA 通过</dt>
                  <dd>{smartSummary.qa_pass_count ?? 0}（待 Review）</dd>
                </div>
                <div>
                  <dt>Token</dt>
                  <dd>{smartSummary.token_usage?.total_tokens ?? 0}</dd>
                </div>
              </dl>
              {smartSummary.abandon_reason ? (
                <p className="muted">放弃原因：{smartSummary.abandon_reason}</p>
              ) : null}
              {smartSummary.errors && smartSummary.errors.length > 0 ? (
                <ul className="muted">
                  {smartSummary.errors.map((e, i) => (
                    <li key={i}>{e.message ?? e.detail}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
          {drafts.length > 0 ? (
            <div className="crawl-drafts">
              <h3>本地草稿（API 断线兜底）</h3>
              <ul>
                {drafts.map((d, i) => (
                  <li key={`${d.base_url}-${i}`}>
                    <span>
                      {d.name} · {d.base_url}
                    </span>
                    <button type="button" className="btn ghost" onClick={() => clearDraft(i)}>
                      清除
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>

        <section className="panel">
          <h2>发现候选</h2>
          <p className="muted">provider：{discovery.provider} · 不确认不入注册表</p>
          <form className="crawl-form" onSubmit={onDiscover}>
            <label>
              搜索词
              <input
                value={discoverQuery}
                onChange={(e) => setDiscoverQuery(e.target.value)}
                required
              />
            </label>
            <button type="submit" className="btn primary">
              发现站点
            </button>
          </form>
          <ul className="crawl-list">
            {discovery.candidates.map((c) => (
              <li key={c.id}>
                <div>
                  <strong>{c.name}</strong>
                  <p className="muted">{c.base_url}</p>
                  {c.snippet ? <p className="muted">{c.snippet}</p> : null}
                </div>
                <button type="button" className="btn primary" onClick={() => onConfirm(c)}>
                  确认入库
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="panel soft">
        <h2>自动采集调度</h2>
        <dl className="meta-grid">
          <div>
            <dt>调度环</dt>
            <dd>{scheduler.enabled ? "运行中" : "已停止"}</dd>
          </div>
          <div>
            <dt>最近状态</dt>
            <dd>{scheduler.last_status}</dd>
          </div>
          <div>
            <dt>最近抓取 / 入库</dt>
            <dd>
              {scheduler.last_fetch_count} / {scheduler.last_ingest_count}
            </dd>
          </div>
          <div>
            <dt>最近结束</dt>
            <dd>{scheduler.last_finished_at ?? "—"}</dd>
          </div>
        </dl>
        {scheduler.last_error ? <p className="muted">错误：{scheduler.last_error}</p> : null}
        <div className="btn-row">
          <button type="button" className="btn primary" onClick={() => void onToggleScheduler()}>
            {scheduler.enabled ? "停止自动采集" : "启动自动采集"}
          </button>
          <button
            type="button"
            className="btn"
            disabled={manualRunning}
            onClick={() => void onTriggerCrawlOnce()}
          >
            {manualRunning ? "采集中…" : "立即采集一轮"}
          </button>
        </div>
        <p className="muted">
          自动环仅在空闲窗内 run_once；「立即采集一轮」为 operator 手动触发（跳过空闲窗，仍遵守
          crawl_policy）。策略编辑请前往设置中心。
        </p>
        {manualSummary ? (
          <dl className="meta-grid">
            <div>
              <dt>本轮来源</dt>
              <dd>{manualSummary.trigger_source}</dd>
            </div>
            <div>
              <dt>本轮状态</dt>
              <dd>{manualSummary.status}</dd>
            </div>
            <div>
              <dt>抓取 / 入库</dt>
              <dd>
                {manualSummary.fetch_count} / {manualSummary.ingest_count}
              </dd>
            </div>
            <div>
              <dt>错误数</dt>
              <dd>{manualSummary.error_count}</dd>
            </div>
          </dl>
        ) : null}
        {manualSummary && manualSummary.errors.length > 0 ? (
          <ul className="crawl-windows">
            {manualSummary.errors.map((e, i) => (
              <li key={`${e.url}-${i}`}>
                {e.status}: {e.url || "(n/a)"} {e.detail ? `— ${e.detail}` : ""}
              </li>
            ))}
          </ul>
        ) : null}
      </section>

      <section className="panel soft">
        <h2>采集计划</h2>
        <p className="muted">
          crawl_policy 只读展示。
          <Link to="/settings">前往设置中心编辑</Link>
          （策略编辑单一入口）。
        </p>
        <dl className="meta-grid">
          <div>
            <dt>max_concurrent</dt>
            <dd>{policy.max_concurrent}</dd>
          </div>
          <div>
            <dt>request_interval_seconds</dt>
            <dd>{policy.request_interval_seconds}</dd>
          </div>
          <div>
            <dt>max_urls_per_run</dt>
            <dd>{policy.max_urls_per_run}</dd>
          </div>
          <div>
            <dt>policy.enabled</dt>
            <dd>{policy.enabled ? "true" : "false"}</dd>
          </div>
        </dl>
        <ul className="crawl-windows">
          {sources.idle_windows.map((w) => (
            <li key={`${w.start}-${w.end}-${w.label ?? ""}`}>
              {w.label ?? "window"} · {w.start}–{w.end}
            </li>
          ))}
        </ul>
        <p className="muted">下次窗口倒计时：{countdown}</p>
      </section>

      <section className="panel">
        <h2>粘贴入库</h2>
        <p className="muted">接 IngestContentPaste；入库后停在 ingested，未 Review 不可选题。</p>
        <form className="crawl-form" onSubmit={onPasteIngest}>
          <label>
            正文
            <textarea
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              rows={5}
              required
            />
          </label>
          <label>
            来源 URL（可选）
            <input
              value={pasteUrl}
              onChange={(e) => setPasteUrl(e.target.value)}
              placeholder="https://…"
            />
          </label>
          <button type="submit" className="btn primary">
            粘贴入库
          </button>
        </form>
      </section>

      <section className="panel soft">
        <h2>采集进度</h2>
        <div className="crawl-dist-grid">
          <DistBar title="状态分布" data={progress.by_pipeline_status} />
          <DistBar title="题型分布" data={progress.by_item_kind} />
          <DistBar title="学科分布" data={progress.by_subject} />
        </div>
        <h3>抓取时间线</h3>
        {progress.recent_fetch_logs.length === 0 ? (
          <p className="muted">尚无抓取日志</p>
        ) : (
          <ol className="crawl-timeline">
            {progress.recent_fetch_logs.map((log) => (
              <li key={log.id}>
                <span className="chip">{log.status}</span>
                <span className="chip quiet">{log.trigger_source ?? "auto"}</span>
                <span>{log.url}</span>
                <span className="muted">
                  {log.content_item_id
                    ? `item=${log.content_item_id.slice(0, 8)}…`
                    : "item=—"}
                </span>
                <span className="muted">{log.started_at}</span>
              </li>
            ))}
          </ol>
        )}
      </section>

      {notice ? <p className="notice">{notice}</p> : null}
    </section>
  );
}
