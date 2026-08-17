import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type {
  PageDataSource,
  StartNextActionCommand,
  TodayViewQuery,
} from "@ailos/contracts";
import { postCommand, queryTodayView } from "../api/client";
import { SourceBadge } from "../components/SourceBadge";
import {
  constraintLabel,
  EXAM_ZH,
  kpLabel,
  SUBJECT_ZH,
  taskTypeLabel,
} from "../labels";
import { loadTodayView } from "../mocks/load";

/** TP-20: CCPM Next Action + Twin/emotion HTTP; API down → local mock draft. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const QUOTE_HIDDEN_KEY = "redmancy.daily_quote_hidden";

export function TodayPage() {
  const fallback = loadTodayView();
  const [data, setData] = useState<TodayViewQuery>(fallback);
  const [apiLive, setApiLive] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [quoteHidden, setQuoteHidden] = useState(() => {
    try {
      return localStorage.getItem(QUOTE_HIDDEN_KEY) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await queryTodayView(fallback.student_profile.student_id);
        if (cancelled) return;
        setData(live);
        setApiLive(true);
        setNotice(null);
      } catch {
        if (cancelled) return;
        setApiLive(false);
        setNotice("后端暂不可用，先用本地草稿今日视图；启动 apps/api 后刷新即可接线。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  const action = data.next_action;
  const extras = data.today_extras;

  const quote = useMemo(() => {
    const list = extras.daily_quotes;
    if (!list.length) return null;
    const day = new Date().getDate();
    return list[day % list.length];
  }, [extras.daily_quotes]);

  async function onStart() {
    const command: StartNextActionCommand = {
      command_type: "StartNextAction",
      student_id: data.student_profile.student_id,
      plan_item_id: action?.plan_item_id ?? null,
    };
    if (!apiLive) {
      setNotice("已记下「开始这一步」（本地草稿）。");
      void command;
      return;
    }
    try {
      await postCommand(command);
      setNotice("已开始这一步。");
    } catch {
      setNotice("开始这一步暂时失败，请稍后重试。");
    }
  }

  function hideQuote() {
    setQuoteHidden(true);
    try {
      localStorage.setItem(QUOTE_HIDDEN_KEY, "1");
    } catch {
      /* ignore */
    }
  }

  const progressPct = Math.round(
    (extras.task_progress.completed / Math.max(extras.task_progress.total, 1)) * 100,
  );
  const drumType = data.twin_state.payload.constraint?.type;
  const subjects = data.student_profile.enabled_subjects
    .map((s) => SUBJECT_ZH[s] ?? "学科")
    .join("、");

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>今日</h1>
      <p className="lead">不着急一次做完，先走好系统觉得最值得的下一步。</p>
      <p className="guide-entry">
        <Link className="guide-entry-link" to="/help">
          使用说明
        </Link>
        <span className="muted"> · 了解各页面怎么走</span>
      </p>

      <div className="actions primary-row">
        <button type="button" className="btn primary">
          拍照录入
        </button>
        <span className="muted">拍照为主，打字为辅</span>
      </div>

      {!quoteHidden && quote ? (
        <div className="panel soft quote-card">
          <div className="portrait-topic-head">
            <strong>每日一句</strong>
            <button type="button" className="btn ghost tiny" onClick={hideQuote}>
              关闭
            </button>
          </div>
          <p>{quote.text}</p>
        </div>
      ) : null}

      <div className="panel soft">
        <h3>今日任务</h3>
        <p>
          今日任务 {extras.task_progress.completed}/{extras.task_progress.total}
        </p>
        <div className="progress-track" aria-label="今日任务进度">
          <i style={{ width: `${progressPct}%` }} />
        </div>
        <p className="muted">{extras.task_progress.disclaimer_zh}</p>
      </div>

      <div className="panel hero-panel">
        <p className="eyebrow">下一步</p>
        {action ? (
          <>
            <h2>{action.title}</h2>
            <p>{action.rationale}</p>
            <dl className="meta-grid">
              <div>
                <dt>类型</dt>
                <dd>{taskTypeLabel(action.type)}</dd>
              </div>
              <div>
                <dt>预计</dt>
                <dd>{action.estimated_minutes} 分钟</dd>
              </div>
              <div>
                <dt>内容</dt>
                <dd>{action.knowledge_point_ids.map(kpLabel).join("、")}</dd>
              </div>
            </dl>
            <div className="actions">
              <button type="button" className="btn primary" onClick={() => void onStart()}>
                开始这一步
              </button>
              <Link className="btn ghost" to="/companion">
                先聊聊
              </Link>
            </div>
          </>
        ) : (
          <p>今天还没有下一步，先去设定目标吧。</p>
        )}
        {notice ? <p className="notice">{notice}</p> : null}
      </div>

      <div className="panel soft">
        <h3>每周学习小结</h3>
        <ul className="edge-list">
          <li>本周点亮 {extras.weekly_summary.newly_lit_skills} 个技能单元</li>
          <li>错题闭环 {extras.weekly_summary.mistakes_closed} 道</li>
          <li>下周方向：{extras.weekly_summary.next_week_direction_zh}</li>
        </ul>
      </div>

      <div className="panel soft">
        <h3>此刻状态</h3>
        <p>
          当前重点：{drumType ? constraintLabel(drumType) : "暂无"} · 投入感觉{" "}
          {Math.round(data.emotion_state.engagement * 100)}%
        </p>
        <p className="muted">
          正在学：{subjects} · {EXAM_ZH[data.student_profile.target_exam] ?? "目标考试"}
        </p>
      </div>
    </section>
  );
}
