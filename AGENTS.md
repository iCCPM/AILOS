# AGENTS.md — AILOS 施工总则（每轮必读，优先级仅次于宪法）

> 本文件是施工期的执行纪律。任何编码 Agent（无论使用哪个模型）开始工作前
> 必须读本文件 + `docs/INDEX.md`。
> 最高约束：`prompts/PHASE0_PRODUCT_CONSTITUTION.md`
> + Amendment 001 + Amendment 002 + Amendment 003（均已批准）。

---

## 1. 当前阶段

**PHASE 1 施工中。** Architecture Freeze v2 已批准生效（Amendment 002）。
任务拆解唯一权威：`docs/AILOS_TASK_PACKAGES.md`（TP-00B–00E、TP-01–45，含 Dep / AC / 预估）。
推荐开工序：TP-01 → TP-00B → TP-00C → TP-00D → TP-00E → 其余按 Dep。前端契约在 `packages/contracts`（由 TP-00B–00E 建立）。
当前收口序（owner 2026-08-19）：TP-40 → TP-41 → TP-42 → TP-43 → TP-44 → **TP-45**。试用基线见 `docs/P1_TRIAL_BASELINE.md`。
f0cdc887（TP-43）暂停发布；发布候选以 `git log -1 --grep=^TP-45:` 为准，待 owner 复验。

## 2. 永久铁律（违反即返工，无例外）

1. **禁止积分、徽章、签到**等游戏化机制。
2. **LLM 不得成为核心状态源**——AI 只提议，确定性规则写入
   （见 `docs/AILOS_DETERMINISTIC_AI_BOUNDARY.md`）。
3. **完成 ≠ 掌握**——任务完成不产生 Mastery，只有 Evidence 能。
4. **学校是主系统**——校内作业与考试优先于系统任务
   （见 `docs/AILOS_SCHOOL_CONTEXT.md` §3）。
5. **学科启用是产品配置**——代码中禁止硬编码 `sz_junior_math` 为领域约束；
   启用只看 `student_profile.enabled_subjects` / `target_exam`。
6. **Mastery 挂 L4**——BKT/FSRS 默认 L4 粒度，P1 无 L4 时显式 `l2_fallback`，
   禁止静默改粒度。
7. **错题必须闭环**——未再评不得 Resolved（见 `docs/AILOS_MISTAKE_ENGINE.md`）。
8. **emotion_state 无 AI 直接写路径**——仅规则服务写入。

## 3. 单一事实源原则

- 每个事实只有一个权威位置。引用时说"权威见 X"，禁止两处重复定义。
- 迁移内容必须成对修改：迁出方删除 + 指向，迁入方接收 + 声明权威。
- 禁止双向互相指向（A 说见 B，B 说见 A）。
- 文档地图以 `docs/INDEX.md` 为准；SUPERSEDED 文件只读不改。

## 4. 自主循环规则

- **循环单元**：一次一个 TP，严格按 Dep 依赖顺序。禁止跳序、禁止并行多个 TP。
- **TP 完成定义**（缺一项不算完成）：
  1. 代码实现完毕
  2. 测试全部通过
  3. 对照该 TP 的 AC 逐条自检通过
  4. `docs/TRACEABILITY.md` 对应条款更新
  5. 一个 commit，message 格式：`TP-XX: <简述>`
- TP 内部的实现、测试、debug 全部自主，无需请示。

## 5. 立即停止条件（满足任一即停，禁止硬闯）

1. 同一测试连续 3 次未通过，或同一文件反复修改 3 轮仍未稳定。
2. 发现文档之间、或文档与既有代码矛盾。
3. 需要跨 TP 修改强耦合文件：`AILOS_DOMAIN_MODEL` / `AILOS_EVENT_MODEL` /
   `AILOS_DATABASE_SCHEMA` / `AILOS_STATE_MACHINES` / `TRACEABILITY`
   （这些文件必须同一轮内修改，不得跨批次）。
4. 需要引入文档未批准的新依赖。
5. 发现自己想删测试、改 AC、改 TRACEABILITY 来让结果通过——
   **此行为永久禁止，出现即停**。

## 6. 上报格式（停下时）

```text
卡点：<哪个 TP / 哪个文件 / 哪条测试>
已尝试：<列出每次尝试与结果>
失败原文：<第 3 次的完整报错>
候选解法 A：<方案 + 代价>
候选解法 B：<方案 + 代价>
等待人工裁决，未获指令前不改代码。
```

## 7. 范围护栏

- 标 `[仅架构占位]` 的能力：只建接口/表结构占位，禁止实现逻辑。
- 标 `[P1 构建]` 的能力：按文档完整实现。
- Phase 1 启用范围：1 名学生（中考方向）+ sz_junior_math + 情绪最小版
  + 学校最小版（日历 + 考试日程 + 作业拍照入口）。其余不建。

## 8. 每次会话开工清单

1. 读本文件。
2. 读 `docs/INDEX.md` 确认现行文档地图。
3. 读当前 TP 的 Objective / Rules / Dep / AC / 交付物。
4. 确认 Dep 所列 TP 已全部完成（git log 中有对应 commit）。
5. **后端 TP 落地时必须把对应 mock 替换为真实 API，并在该 TP 的完成报告中说明**（对照 TP-00B 页面→待对接表与 `packages/contracts`）。禁止另起一套字段名。
6. 才开始写代码。
