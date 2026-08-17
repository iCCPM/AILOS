/**
 * Settings「题库」— browse content_item / published questions with filters.
 * Answers may be hidden; attempt_summary shows elapsed_ms / correctness.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import type { QuestionBankItem, QuestionBankQuery } from "@ailos/contracts";
import {
  queryQuestionBank,
  type QuestionBankFilterParams,
} from "../api/client";
import {
  difficultyBandLabel,
  inventoryStatusLabel,
  itemKindLabel,
  sourceLayerLabel,
} from "../labels";

const EMPTY: QuestionBankQuery = {
  total: 0,
  limit: 50,
  offset: 0,
  items: [],
  facets: {
    inventory_status: {},
    item_kind: {},
    source_layer: {},
    difficulty_band: {},
    l2_id: {},
    knowledge_points: { l1: [], l2: [], l3: [], l4: [] },
  },
};

function formatElapsed(ms: number | null | undefined): string {
  if (ms == null || ms < 0) return "—";
  if (ms < 1000) return `${ms} ms`;
  const sec = ms / 1000;
  if (sec < 60) return `${sec.toFixed(1)} 秒`;
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m} 分 ${s} 秒`;
}

function attemptLine(item: QuestionBankItem): string {
  const a = item.attempt_summary;
  if (!a || a.attempt_count === 0) return "尚未作答";
  const last =
    a.last_is_correct === true
      ? "最近正确"
      : a.last_is_correct === false
        ? "最近错误"
        : "最近未判定";
  return (
    `作答 ${a.attempt_count} 次 · 对 ${a.correct_count} / 错 ${a.incorrect_count}` +
    ` · ${last}` +
    ` · 最近用时 ${formatElapsed(a.last_elapsed_ms)}` +
    (a.avg_elapsed_ms != null
      ? ` · 平均 ${formatElapsed(Math.round(a.avg_elapsed_ms))}`
      : "")
  );
}

function kpPath(item: QuestionBankItem): string {
  const parts = [
    item.l1_name || item.l1_id,
    item.l2_name || item.l2_id,
    item.l3_name || item.l3_id,
    item.l4_name || item.l4_id,
  ].filter(Boolean);
  return parts.length ? parts.join(" › ") : "未挂知识点";
}

export function QuestionBankPanel() {
  const [data, setData] = useState<QuestionBankQuery>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hideAnswers, setHideAnswers] = useState(true);
  const [filters, setFilters] = useState<QuestionBankFilterParams>({
    limit: 50,
    offset: 0,
  });

  const load = useCallback(async (next: QuestionBankFilterParams) => {
    setLoading(true);
    setError(null);
    try {
      const res = await queryQuestionBank(next);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setData(EMPTY);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(filters);
  }, [filters, load]);

  const patchFilter = (patch: Partial<QuestionBankFilterParams>) => {
    setFilters((prev) => ({ ...prev, ...patch, offset: 0 }));
  };

  const pageLabel = useMemo(() => {
    const start = data.total === 0 ? 0 : data.offset + 1;
    const end = Math.min(data.offset + data.items.length, data.total);
    return `第 ${start}–${end} 条 / 共 ${data.total} 条`;
  }, [data]);

  const kp = data.facets.knowledge_points;

  return (
    <section className="panel soft question-bank">
      <h2>题库</h2>
      <p className="muted">
        浏览采集流水线与已发布试题。可按 L1–L4、题型、难度、来源、入库状态筛选；
        作答时间 / 对错来自 QuestionAttempt 汇总（尚无作答时显示「尚未作答」）。
      </p>

      <div className="bank-toolbar">
        <label className="settings-check">
          <input
            type="checkbox"
            checked={hideAnswers}
            onChange={(e) => setHideAnswers(e.target.checked)}
          />
          隐藏答案与解析
        </label>
        <label>
          关键词
          <input
            value={filters.q ?? ""}
            placeholder="题干 / 来源 URL / 知识点"
            onChange={(e) => patchFilter({ q: e.target.value })}
          />
        </label>
      </div>

      <div className="bank-filters settings-form">
        <label>
          入库状态
          <select
            value={filters.inventory_status ?? ""}
            onChange={(e) =>
              patchFilter({ inventory_status: e.target.value || undefined })
            }
          >
            <option value="">全部</option>
            <option value="pending">
              待入库 ({data.facets.inventory_status.pending ?? 0})
            </option>
            <option value="published">
              已入库 ({data.facets.inventory_status.published ?? 0})
            </option>
            <option value="rejected">
              已拒绝 ({data.facets.inventory_status.rejected ?? 0})
            </option>
          </select>
        </label>
        <label>
          L1
          <select
            value={filters.l1_id ?? ""}
            onChange={(e) =>
              patchFilter({
                l1_id: e.target.value || undefined,
                l2_id: undefined,
                l3_id: undefined,
                l4_id: undefined,
              })
            }
          >
            <option value="">全部</option>
            {kp.l1.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          L2
          <select
            value={filters.l2_id ?? ""}
            onChange={(e) =>
              patchFilter({
                l2_id: e.target.value || undefined,
                l3_id: undefined,
                l4_id: undefined,
              })
            }
          >
            <option value="">全部</option>
            {kp.l2.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          L3
          <select
            value={filters.l3_id ?? ""}
            onChange={(e) =>
              patchFilter({
                l3_id: e.target.value || undefined,
                l4_id: undefined,
              })
            }
          >
            <option value="">全部</option>
            {kp.l3.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          L4
          <select
            value={filters.l4_id ?? ""}
            onChange={(e) =>
              patchFilter({ l4_id: e.target.value || undefined })
            }
          >
            <option value="">全部</option>
            {kp.l4.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          题型
          <select
            value={filters.item_kind ?? ""}
            onChange={(e) =>
              patchFilter({ item_kind: e.target.value || undefined })
            }
          >
            <option value="">全部</option>
            {Object.keys(data.facets.item_kind)
              .sort()
              .map((k) => (
                <option key={k} value={k}>
                  {itemKindLabel(k)} ({data.facets.item_kind[k]})
                </option>
              ))}
          </select>
        </label>
        <label>
          难度
          <select
            value={filters.difficulty_band ?? ""}
            onChange={(e) =>
              patchFilter({ difficulty_band: e.target.value || undefined })
            }
          >
            <option value="">全部</option>
            {(["easy", "medium", "hard", "unknown"] as const).map((b) =>
              data.facets.difficulty_band[b] != null ? (
                <option key={b} value={b}>
                  {difficultyBandLabel(b)} ({data.facets.difficulty_band[b]})
                </option>
              ) : null,
            )}
          </select>
        </label>
        <label>
          试题来源
          <select
            value={filters.source_layer ?? ""}
            onChange={(e) =>
              patchFilter({ source_layer: e.target.value || undefined })
            }
          >
            <option value="">全部</option>
            {Object.keys(data.facets.source_layer)
              .sort()
              .map((k) => (
                <option key={k} value={k}>
                  {sourceLayerLabel(k)} ({data.facets.source_layer[k]})
                </option>
              ))}
          </select>
        </label>
      </div>

      <div className="bank-pager btn-row">
        <span className="muted">{loading ? "加载中…" : pageLabel}</span>
        <button
          type="button"
          className="btn ghost tiny"
          disabled={loading || (filters.offset ?? 0) <= 0}
          onClick={() =>
            setFilters((prev) => ({
              ...prev,
              offset: Math.max(0, (prev.offset ?? 0) - (prev.limit ?? 50)),
            }))
          }
        >
          上一页
        </button>
        <button
          type="button"
          className="btn ghost tiny"
          disabled={
            loading ||
            (filters.offset ?? 0) + (filters.limit ?? 50) >= data.total
          }
          onClick={() =>
            setFilters((prev) => ({
              ...prev,
              offset: (prev.offset ?? 0) + (prev.limit ?? 50),
            }))
          }
        >
          下一页
        </button>
        <button
          type="button"
          className="btn ghost tiny"
          disabled={loading}
          onClick={() => void load(filters)}
        >
          刷新
        </button>
      </div>

      {error ? (
        <p className="settings-feedback error">
          题库加载失败（请确认 apps/api 已启动）：{error}
        </p>
      ) : null}

      {data.items.length === 0 && !loading ? (
        <p className="muted">当前筛选无题目。</p>
      ) : (
        <ul className="bank-list">
          {data.items.map((item) => (
            <li key={item.content_item_id} className="bank-card">
              <div className="bank-card-meta">
                <span className="chip">
                  {inventoryStatusLabel(item.inventory_status)}
                </span>
                <span className="chip quiet">{itemKindLabel(item.item_kind)}</span>
                <span className="chip quiet">
                  {difficultyBandLabel(item.difficulty_band)}
                  {item.difficulty_est != null
                    ? ` · ${item.difficulty_est.toFixed(2)}`
                    : ""}
                </span>
                <span className="chip quiet">
                  {sourceLayerLabel(item.source_layer)}
                </span>
                <span className="chip quiet">{item.pipeline_status}</span>
              </div>
              <p className="bank-stem">{item.stem || "（无题干）"}</p>
              {item.options ? (
                <ul className="bank-options">
                  {Object.entries(item.options).map(([k, v]) => (
                    <li key={k}>
                      <strong>{k}.</strong> {v}
                    </li>
                  ))}
                </ul>
              ) : null}
              {!hideAnswers ? (
                <div className="bank-answer">
                  <p>
                    <span className="muted">答案：</span>
                    {item.answer ?? "—"}
                  </p>
                  {item.explanation ? (
                    <p>
                      <span className="muted">解析：</span>
                      {item.explanation}
                    </p>
                  ) : null}
                </div>
              ) : (
                <p className="muted tiny">答案已隐藏</p>
              )}
              <p className="muted tiny">{kpPath(item)}</p>
              <p className="muted tiny">
                来源 URL：{item.source_url ?? "—"}
                {item.collected_at ? ` · 采集 ${item.collected_at}` : ""}
              </p>
              <p className="bank-attempt">{attemptLine(item)}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
