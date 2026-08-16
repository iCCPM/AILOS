# PHASE1_AUTORUN — Phase 1 自动连续开发运行手册

> 用法：每个新 Cursor 会话只需说「按 prompts/PHASE1_AUTORUN.md 执行」。
> 常驻纪律在 AGENTS.md（自动加载），本文件不重复，只定义运行流程。
> 已批准：Amendment 001 + 002、OD-REUSE、OD-STACK、OD-COMPANION-RETENTION。

---

## 1. 开工 / 继续指令（Agent 每轮执行）

1. 读 `AGENTS.md` 与 `docs/AILOS_TASK_PACKAGES.md`。
2. 用 `git log --oneline` 确定已完成的 TP，按 Dep 依赖找到下一个可开工的 TP。
   推荐序：TP-01 → TP-00B → TP-00C → TP-00D → TP-00E → 其余按 Dep。
3. 读该 TP 的 Objective / Rules / Dep / AC / 交付物 / Trace。
4. 自主完成：实现 → 测试 → AC 逐条自检 → 更新 TRACEABILITY →
   一个 commit（message：`TP-XX: <简述>`）。
5. 输出 TP 报告（见 §3），然后：
   - 若该 TP 在 §2 人工闸口清单中 → **停止，等待人工验收**；
   - 否则继续下一个可开工的 TP，直到撞上闸口或 AGENTS.md §5 停止条件。

## 2. 人工闸口（这些 TP 完成后必须停下等验收）

| TP | 为什么卡住 |
|---|---|
| TP-01 仓库骨架 | 地基方向确认 |
| TP-00B 前端 Mock 原型 | 给女儿们看，收集产品反馈 |
| TP-00C 目标画像 Mock | 覆盖式 Bloom 绿阶与情绪弱化，先对齐产品语言 |
| TP-00D 目标画像全景层 | L1/L2 全覆盖与钻取交互，对齐图谱权威清单 |
| TP-00E 试用反馈修订 | 中文化、品牌、输入与陪伴语气，对齐真实试用 |
| TP-03 事件日志与重放 | 全系统状态之源，错不得 |
| TP-07 Evidence 管道 | 「完成≠掌握」的执法点 |
| TP-08/09/10 FSRS/BKT/Mastery | 三引擎一并验收 |
| TP-13 CCPM Planning | 规划大脑，系统核心 |
| TP-18 AI Orchestrator | 确定性边界执法者 |
| TP-20 Twin UX 真数据 | 页面从 mock 变活的总验收 |

未列入的 TP：可 2–3 个连续自主完成后再汇报一批。

## 3. TP 报告格式（每个 TP 完成后必输出）

```text
TP-XX <名称> 完成报告
- 实现：<交付物清单，对照 TP 定义>
- 测试：<通过数/总数，关键测试名>
- AC 自检：<逐条 ✅/❌>
- TRACEABILITY：更新的条款编号
- mock 对接：本 TP 把哪些 mock 换成了真实 API（无则写"无"）
- commit：<hash>
- 偏离/风险：<无 | 说明>
```

## 4. 模型路由（人工在每个会话开始前选择模型）

- **强模型（Grok 4.6 级）**：TP-00B、TP-03、TP-07、TP-08/09/10、TP-13、
  TP-16、TP-18、TP-20。
- **自研/低成本模型**：其余机械性 TP（骨架、CRUD、状态机、迁移等）。
- 若自研模型在同一 TP 触发 2 次「停止条件」，该 TP 改回强模型重跑，
  并在 TP 报告中记录。

## 5. 永久禁令速查（详细版见 AGENTS.md）

无积分徽章签到 · LLM 不进核心状态 · 完成≠掌握 · 学校优先 ·
学科是配置不是硬编码 · Mastery 挂 L4 · 错题必闭环 ·
emotion 仅规则写入 · 禁止删测试/改 AC 来通过 · 文档矛盾必上报。
