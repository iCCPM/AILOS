import { useEffect, useState } from "react";
import type { PageDataSource, TwinPanelQuery } from "@ailos/contracts";
import { GoalPortraitCard } from "../components/GoalPortraitCard";
import { SourceBadge } from "../components/SourceBadge";
import { BUFFER_ZH, constraintLabel, kpLabel } from "../labels";
import { loadTwinPanel } from "../mocks/load";
import { queryTwinPanel } from "../api/client";

/** TP-20: Twin panel HTTP (Drum/证据/情绪); API down → local mock draft. */
const source: PageDataSource = {
  mode: "api",
  pending_tps: [],
};

const emotionDims = [
  ["confidence", "自信"],
  ["frustration", "挫败"],
  ["anxiety", "焦虑"],
  ["boredom", "无聊"],
  ["engagement", "投入"],
] as const;

export function TwinPage() {
  const fallback = loadTwinPanel();
  const [data, setData] = useState<TwinPanelQuery>(fallback);
  const [notice, setNotice] = useState<string | null>(null);
  const drum = data.twin_state.payload.constraint;
  const buffers = data.twin_state.payload.buffers;

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await queryTwinPanel(fallback.student_profile.student_id);
        if (cancelled) return;
        setData(live);
        setNotice(null);
      } catch {
        if (cancelled) return;
        setNotice("后端暂不可用，先用本地草稿画像；启动 apps/api 后刷新即可接线。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fallback.student_profile.student_id]);

  return (
    <section className="page">
      <SourceBadge source={source} />
      <h1>学习画像</h1>
      <p className="lead">先看当前重点、学习余量与目标画像；完成多少题不是主指标。</p>
      {notice ? <p className="notice">{notice}</p> : null}

      <GoalPortraitCard portrait={data.goal_portrait} />

      <div className="twin-grid">
        <div className="panel drum-panel">
          <p className="eyebrow">当前重点</p>
          {drum?.is_drum ? (
            <>
              <h2>当前重点：{constraintLabel(drum.type)}</h2>
              <p>相关内容：{kpLabel(drum.target_ref)}</p>
              <p className="muted">优先照顾这块，别被别的练习挤走。</p>
              <p className="debug-meta">调试 · 约束分 {drum.score.toFixed(2)} · {drum.algorithm_version}</p>
            </>
          ) : (
            <p>当前还没有明确重点，可能需要先设定目标。</p>
          )}
        </div>

        <div className="panel">
          <h2>学习余量</h2>
          <ul className="buffer-list">
            {buffers.map((b) => {
              const meta = BUFFER_ZH[b.buffer_type];
              const colorLabel = meta?.colorZh[b.color] ?? b.color;
              return (
                <li key={b.buffer_type} className={`buffer color-${b.color.toLowerCase()}`}>
                  <div>
                    <strong>{meta?.name ?? "学习余量"}</strong>
                    <p className="muted tight">{meta?.blurb}</p>
                  </div>
                  <span>{colorLabel}</span>
                </li>
              );
            })}
          </ul>
        </div>

        <div className="panel">
          <h2>情绪五维</h2>
          <p className="muted">由规则根据学习过程估计，不是随便打的心情分。</p>
          <ul className="emotion-list">
            {emotionDims.map(([key, label]) => (
              <li key={key}>
                <span>{label}</span>
                <div className="bar">
                  <i style={{ width: `${data.emotion_state[key] * 100}%` }} />
                </div>
                <span>{data.emotion_state[key].toFixed(2)}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel soft">
          <h2>技能熟悉度（摘要）</h2>
          <p className="muted">连续熟悉度与证据次数一起看；完成题数不是掌握。</p>
          <ul className="edge-list">
            {data.mastery_states.map((m) => (
              <li key={m.knowledge_point_id}>
                {kpLabel(m.knowledge_point_id)} · 综合约{" "}
                {Math.round(m.display_mastery * 100)}% · 熟悉约{" "}
                {Math.round(m.p_know * 100)}% · 记得住约{" "}
                {Math.round(m.retrievability * 100)}% · 证据 {m.observation_count} 次
                {m.evidence_insufficient ? " · 证据不足" : ""}
                <span className="debug-meta"> · {m.blend_formula_version}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
