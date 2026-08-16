# AILOS Learning Control Loop（历史附录）

**Status:** SUPERSEDED by Phase 0.5  
**现行内核：** [AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md](./AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md)

本文保留 Phase 0 逐步规格中仍有效的评估/证据细节，**不得再作为主环**。主环已改为约束识别 → 关键链 → 缓冲计划。

---

完成任务 **不等于** 掌握知识。打破非约束也不等于进步。

---

## 1. 正式闭环

```text
Goal
→ Student State
→ Diagnosis
→ Planning
→ Learning
→ Assessment
→ Evidence
→ Mastery Update
→ Student State Update
→ Plan Adaptation
→ Next Action
```

Constitution 原文还包含 Knowledge Graph、Forgetting、Reinforcement、Transfer、Reassessment、Goal Achievement。它们不是另一条环，而是本环的内嵌能力：

| Constitution 步骤 | 嵌入位置 |
|---|---|
| Knowledge Graph | Diagnosis / Planning 的结构输入 |
| Diagnostic Assessment | Diagnosis 的默认手段 |
| Practice + AI Tutor | Learning |
| Forgetting Prediction | Student State / Plan Adaptation |
| Reinforcement | Planning 生成 Recall 类任务 |
| Transfer Learning | Assessment 的迁移题 + Evidence 类型 |
| Reassessment | Assessment 的周期性触发 |
| Goal Achievement | Goal 状态机 Achieved |

---

## 2. 逐步规格

每一节包含：输入、输出、数据来源、核心规则、AI、确定性、测试、追踪。

### 2.1 Goal

| 项 | 说明 |
|---|---|
| 输入 | 学生意图、考试日期、学科、约束（时间/材料） |
| 输出 | `LearningGoal`（Active）+ 一组 `LearningObjective` |
| 数据来源 | 学生声明；可选：成绩单/考纲（AI 抽取后人工或规则确认） |
| 核心规则 | 目标必须可评估；必须绑定知识域；必须有时间约束或显式“无截止日期” |
| AI | 可把自然语言变成 Objective 草案 |
| 确定性 | 目标状态机、约束合法性 |
| 测试 | 无知识点绑定的 Goal 无法激活；无评估标准无法 Achieved |
| 追踪 | `GoalCreated` / `GoalUpdated` |

### 2.2 Student State

| 项 | 说明 |
|---|---|
| 输入 | Twin 的 State 层（Mastery、Knowledge/Skill/Learning State）+ TimeProfile |
| 输出 | 只读快照，供 Diagnosis/Planning 使用 |
| 数据来源 | 最新 `MasterySnapshot` + Forgetting 预测 + 未完成任务 |
| 核心规则 | State 只能由 Evidence 管道更新，不能由 UI 或 LLM 直接写 |
| AI | 可生成自然语言解释，解释不是状态 |
| 确定性 | 快照读取、时间衰减（FSRS retrievability） |
| 测试 | 同一事件日志重放 → 同一 State |
| 追踪 | `MasterySnapshotTaken` |

### 2.3 Diagnosis

| 项 | 说明 |
|---|---|
| 输入 | Goal、知识图谱、当前 Mastery、历史 Mistake、诊断测验结果 |
| 输出 | Knowledge Gap、Skill Gap、遗忘风险项、优先修复集合 |
| 数据来源 | Diagnostic Assessment + Twin + Graph 前置闭包 |
| 核心规则 | 缺口必须指向节点 ID；禁止只输出散文；前置未掌握不得标记后续为“已掌握” |
| AI | 解释“为什么是这些缺口”；建议优先级 |
| 确定性 | 图算法算前置闭包；阈值规则筛 gap；BKT/FSRS 读数 |
| 测试 | 给定图与掌握向量，gap 集合可预测 |
| 追踪 | `DiagnosisCompleted` |

### 2.4 Planning

| 项 | 说明 |
|---|---|
| 输入 | Goal、Gap、TimeProfile、遗忘队列、认知负荷预算 |
| 输出 | `LearningPlan` + `PlanItem[]`（今日/本周） |
| 数据来源 | Time Budget Engine + Forgetting Engine + Mastery |
| 核心规则 | 计划必须可放入时间预算；必须混合 New / Recall / Transfer / Reassessment；不得只排“新内容” |
| AI | 解释计划；提议任务类型与话术 |
| 确定性 | OR-Tools/规则调度、冲突检测、负荷上限 |
| 测试 | 超时预算的计划非法；无 Recall 项当遗忘队列非空则非法 |
| 追踪 | `PlanGenerated` / `PlanAdapted` |

### 2.5 Learning

| 项 | 说明 |
|---|---|
| 输入 | 当前 `LearningTask`、脚手架级别、AI 角色策略 |
| 输出 | `LearningActivity` 流、中间行为事件 |
| 数据来源 | 学生操作、AI 对话、语音/图片 |
| 核心规则 | 学习过程中的提示次数计入脚手架证据（高提示 ≠ 独立掌握） |
| AI | Teacher/Coach/Companion 实施教学 |
| 确定性 | 任务状态机、时长、提示计数 |
| 测试 | InProgress 超时 → Expired/Paused 规则 |
| 追踪 | `TaskStarted` / `StudySessionStarted` / `AIInteractionCreated` |

### 2.6 Assessment

| 项 | 说明 |
|---|---|
| 输入 | 目标知识点、能力层级、期望难度、是否允许工具/提示 |
| 输出 | `AssessmentAttempt` 结构化结果 |
| 数据来源 | 题目作答、口语、过程步骤 |
| 核心规则 | 评估必须事先声明：测 Recall 还是 Transfer；有提示的作答降权 |
| AI | 开放题评分建议、步骤诊断 |
| 确定性 | 客观题判分；评分进入 Evidence 前的 schema 校验 |
| 测试 | 未 Submitted 不能 Evaluated；评分可复现或可审计 |
| 追踪 | `AssessmentStarted` / `AssessmentCompleted` |

### 2.7 Evidence

| 项 | 说明 |
|---|---|
| 输入 | 原始 LearningEvent |
| 输出 | 规范化 `Evidence`（类型、效度、知识点、能力、置信） |
| 数据来源 | 作答、错题闭环、间隔后再测、讲解、应用 |
| 核心规则 | 原始事件不可变；Evidence 可修订但留版本；AI 分类必须带置信度，低置信进入人工队列 |
| AI | 从对话/图片抽取候选证据 |
| 确定性 | 权重表、去重、绑定校验 |
| 测试 | 同一事件不能生成两条冲突 Mastery 证据而不记录冲突 |
| 追踪 | `EvidenceCreated` |

证据类型最小集：

- IndependentCorrect（独立正确）
- ScaffoldedCorrect（有提示正确）
- VariantCorrect（变式正确）
- TransferCorrect（迁移正确）
- SpacedCorrect（间隔后再正确）
- ExplanationQuality（能讲清楚）
- ApplicationSuccess（能应用）
- Failure / PersistentFailure

### 2.8 Mastery Update

| 项 | 说明 |
|---|---|
| 输入 | Evidence 批次、旧 Snapshot、FSRS 卡片状态、BKT 技能状态 |
| 输出 | 新 `Mastery` + `MasterySnapshot` |
| 数据来源 | 仅 Evidence + 时间 |
| 核心规则 | 禁止 `mastery = 正确数/总数`；禁止 TaskCompleted 直接拉升；连续值 0–1 |
| AI | 不写 Mastery。最多解释变化 |
| 确定性 | BKT 更新、FSRS 更新、证据加权合成（公式见 OPEN `OD-MASTERY-BLEND`） |
| 测试 | 事件重放幂等；黄金日志回归 |
| 追踪 | `MasteryUpdated` |

### 2.9 Student State Update

| 项 | 说明 |
|---|---|
| 输入 | 新 Mastery、行为、动机代理指标、时间使用 |
| 输出 | Twin State 新版本 |
| 核心规则 | Twin 是投影，不是另一套手写状态 |
| 测试 | Twin 可从事件完全重建 |

### 2.10 Plan Adaptation

| 项 | 说明 |
|---|---|
| 输入 | 新 State、Goal 风险、时间冲突、遗忘队列变化 |
| 输出 | 改编后的 Plan / 任务插入或降级 |
| 核心规则 | 目标 AtRisk 时优先缺口与遗忘，而不是新进度 |
| AI | 说明“为什么计划变了” |
| 确定性 | 触发条件和重排算法 |
| 追踪 | `PlanAdapted` |

### 2.11 Next Action

| 项 | 说明 |
|---|---|
| 输入 | 改编后计划、当前时间窗、认知负荷 |
| 输出 | 单一下一步（或显式“休息”） |
| 核心规则 | 同时只推一个主行动，避免选择过载 |
| AI | 可用 Companion 语气呈现 |
| 确定性 | 优先级函数 |
| 测试 | 有到期 Recall 时不得推荐无关新课 |
| 追踪 | `NextActionIssued` |

---

## 3. “完成”与“掌握”的分离

```text
LearningTask.Completed
        ↓
   只表示过程结束
        ↓
  若无合格 Evidence
        ↓
   Mastery 不变
```

合格 Evidence 的最低门槛（MVP）：

- 客观题：独立作答且无关键提示；
- 或间隔后再测正确；
- 或变式/迁移成功。

仅观看讲解、仅复制答案、仅任务打卡 → **零掌握增量**（可记行为证据，权重 0）。

---

## 4. 引擎在环中的位置

```text
Time Budget Engine ──┐
Forgetting Engine  ──┼── Planning
Mastery Engine     ──┘
        │
        ▼
Mistake Engine ── Learning / Assessment
        │
        ▼
Evidence Pipeline ── Mastery Engine
```

调度实现：**复用 OR-Tools**（时间）+ **复用 FSRS**（复习到期）+ **复用/封装 BKT**（技能掌握），AILOS 自研的是把它们编排进 Goal 闭环，而不是再发明曲线公式。
