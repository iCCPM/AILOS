import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type {
  CreateAndActivateGoalCommand,
  PageDataSource,
  StartNextActionCommand,
  SubmitNextActionAnswerCommand,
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

/** TP-41: live Today loop. Core writes fail closed when API is down. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const QUOTE_HIDDEN_KEY = "redmancy.daily_quote_hidden";
const FAIL_CLOSED =
  "后端不可用，无法设定目标、开始或提交。请启动 apps/api 后刷新。";

export function TodayPage() {
  const fallback = loadTodayView();
  const [data, setData] = useState<TodayViewQuery>(fallback);
  const [apiLive, setApiLive] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [choice, setChoice] = useState("");
  const [quoteHidden, setQuoteHidden] = useState(() => {
    try {
      return localStorage.getItem(QUOTE_HIDDEN_KEY) === "1";
    } catch {
      return false;
    }
  });

  async function refreshToday(studentId: string) {
    const live = await queryTodayView(studentId);
    setData(live);
    setApiLive(true);
    const attempt = live.current_attempt;
    if (attempt?.options) {
      const keys = Object.keys(attempt.options);
      if (keys.length && !keys.includes(choice)) {
        setChoice(keys[0] ?? "");
      }
    }
    return live;
  }

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await queryTodayView(fallback.student_profile.student_id);
        if (cancelled) return;
        setData(live);
        setApiLive(true);
        setNotice(null);
        const keys = Object.keys(live.current_attempt?.options ?? {});
        if (keys[0]) setChoice(keys[0]);
      } catch {
        if (cancelled) return;
        setApiLive(false);
        setNotice(FAIL_CLOSED);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  const action = data.next_action;
  const extras = data.today_extras;
  const attempt = data.current_attempt;
  const needsGoal =
    !data.active_goal || action?.type === "set_goal" || action?.title === "先设定目标";

  const quote = useMemo(() => {
    const list = extras.daily_quotes;
    if (!list.length) return null;
    const day = new Date().getDate();
    return list[day % list.length];
  }, [extras.daily_quotes]);

  async function onCreateGoal() {
    if (!apiLive) {
      setNotice(FAIL_CLOSED);
      return;
    }
    const command: CreateAndActivateGoalCommand = {
      command_type: "CreateAndActivateGoal",
      student_id: data.student_profile.student_id,
    };
    try {
      await postCommand(command);
      await refreshToday(data.student_profile.student_id);
      setNotice("目标已激活，可以开始下一步。");
    } catch {
      setNotice("设定目标失败，请稍后重试。");
    }
  }

  async function onStart() {
    if (!apiLive) {
      setNotice(FAIL_CLOSED);
      return;
    }
    const command: StartNextActionCommand = {
      command_type: "StartNextAction",
      student_id: data.student_profile.student_id,
      plan_item_id: action?.plan_item_id ?? null,
    };
    try {
      await postCommand(command);
      const live = await refreshToday(data.student_profile.student_id);
      const keys = Object.keys(live.current_attempt?.options ?? {});
      if (keys[0]) setChoice(keys[0]);
      setNotice("已开始这一步。");
    } catch {
      setNotice("开始这一步暂时失败，请稍后重试。");
    }
  }

  async function onSubmit() {
    if (!apiLive) {
      setNotice(FAIL_CLOSED);
      return;
    }
    if (!attempt) {
      setNotice("还没有正在作答的题目。");
      return;
    }
    const command: SubmitNextActionAnswerCommand = {
      command_type: "SubmitNextActionAnswer",
      student_id: data.student_profile.student_id,
      assessment_id: attempt.assessment_id,
      item_id: attempt.item_id,
      response: choice.trim(),
    };
    try {
      await postCommand(command);
      await refreshToday(data.student_profile.student_id);
      setNotice("答案已提交。");
    } catch {
      setNotice("提交失败，请稍后重试。");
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
        <button type="button" className="btn primary" disabled={!apiLive}>
          拍照录入
        </button>
        <span className="muted">拍照为主，打字为辅</span>
      </div>
      {notice ? <p className="notice">{notice}</p> : null}
      {!apiLive ? (
        <p className="muted">核心学习路径未连接后端，设定目标 / 开始 / 提交已禁用。</p>
      ) : null}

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
            {needsGoal ? (
              <div className="actions">
                <button
                  type="button"
                  className="btn primary"
                  disabled={!apiLive}
                  onClick={() => void onCreateGoal()}
                >
                  设定并激活目标
                </button>
              </div>
            ) : null}
            {attempt ? (
              <div className="panel soft">
                <h3>本题</h3>
                <p>{attempt.stem}</p>
                {attempt.options ? (
                  <div className="actions">
                    {Object.entries(attempt.options).map(([key, label]) => (
                      <label key={key}>
                        <input
                          type="radio"
                          name="trial-choice"
                          value={key}
                          checked={choice === key}
                          disabled={!apiLive}
                          onChange={() => setChoice(key)}
                        />
                        {key}. {label}
                      </label>
                    ))}
                  </div>
                ) : (
                  <input
                    value={choice}
                    disabled={!apiLive}
                    onChange={(ev) => setChoice(ev.target.value)}
                    aria-label="作答"
                  />
                )}
                <div className="actions">
                  <button
                    type="button"
                    className="btn primary"
                    disabled={!apiLive}
                    onClick={() => void onSubmit()}
                  >
                    提交答案
                  </button>
                </div>
              </div>
            ) : null}
            {data.last_feedback ? (
              <p className="muted">
                上次作答：{data.last_feedback.correct ? "正确" : "需再看"} · 粒度{" "}
                {data.last_feedback.grain}
                {data.last_feedback.l2_fallback ? "（显式 l2_fallback）" : ""}
                {data.last_feedback.mistake_state
                  ? ` · 错题 ${data.last_feedback.mistake_state}`
                  : ""}
              </p>
            ) : null}
            <div className="actions">
              <button
                type="button"
                className="btn primary"
                disabled={!apiLive || needsGoal}
                onClick={() => void onStart()}
              >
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
