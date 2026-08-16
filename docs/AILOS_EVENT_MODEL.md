# 事件模型

**Status:** Phase 0 Canonical

事件是系统的系统调用。状态更新只允许作为事件的确定结果（或经校验的 Hybrid commit）。

```text
Event → State Update → Decision
```

---

## 1. 事件目录

### Goal

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| GoalCreated | Draft Goal | 要求补全评估标准 |
| GoalUpdated | 字段变更 | 可能失效计划 |
| GoalActivated | → Active | 触发约束识别与首条关键链 |
| GoalPaused | → Paused | 停止排新任务，保留遗忘 |
| GoalMarkedAtRisk | → AtRisk | 重排，优先缺口/遗忘 |
| GoalAchieved | → Achieved | 停止推进；可选保持复习 |
| GoalAbandoned | → Abandoned | 释放预算 |

### Task / Session

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| TaskAssigned | Planned/Available | 进入队列 |
| TaskStarted | InProgress | 开始 Session |
| TaskCompleted | Completed | **不更新 Mastery**；等待 Evidence |
| TaskSkipped | Skipped | Goal 风险↑；改计划 |
| TaskExpired | Expired | 重排或降级 |
| StudySessionStarted | Session open | 负荷监控 |
| StudySessionEnded | Session close | 时间证据（权重 0 于掌握） |

### Constraint / Chain / Buffer

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| ConstraintRecalculated | Constraint Layer 新快照 | 可能换 Drum |
| CriticalChainBuilt | 新关键链 | 进入缓冲分配 |
| BufferConsumed | 缓冲颜色变化 | 黄/红 → 保护或重排 |
| WasteDetected | 浪费标签 | 拒绝 Next Action |
| QualityUnstable | 质量旗标 | Dispute 或重排 |
| EmotionStateUpdated | Emotion Layer | 降载或 Companion |
| HomeworkCaptured | HomeworkItem | 作业优先入计划 |
| ExamScheduled | ExamSchedule | Exam Buffer / 优先级 |
| ContentPublished | 题库可选题 | Selector |

### 作答与错题

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| QuestionAnswered | Attempt 记录 | 进入评价 |
| QuestionFailed | Attempt fail | 可能创建 Mistake |
| QuestionRetried | 新 Attempt | 证据降权规则 |
| MistakeCreated | Mistake Detected | 启动 OCR/分析 |
| MistakeClassified | 类型+知识点 | 生成变式任务 |
| MistakeResolved | Resolved | 正证据候选 |
| MistakeReopened | Recurring | 加强间隔与变式 |

### 评估与掌握

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| AssessmentStarted | Started | 限制脚手架 |
| AssessmentSubmitted | Submitted | 排队评价 |
| AssessmentCompleted | Evaluated | 生成 Evidence |
| EvidenceCreated | Evidence 版本 | 触发 Mastery |
| EvidenceDisputed | 冻结使用 | 人工 |
| MasteryUpdated | 新 Snapshot | Plan Adaptation、Goal 风险 |
| DiagnosisCompleted | Gap 集合 | Planning |
| PlanGenerated | 新计划版本 | Next Action |
| PlanAdapted | 新计划版本 | Next Action |
| NextActionIssued | 决策记录 | UI 展示 |

### AI

| 事件 | 状态更新 | 可能决策 |
|---|---|---|
| AIInteractionCreated | 交互日志 | 可能产出草案 Command |
| AIProposalRejected | 无内核变化 | 换策略/人工 |
| AIProposalCommitted | 转为领域命令成功 | 同该命令事件 |

---

## 2. 公共事件信封

```text
event_id
event_type
occurred_at
student_id
trace_id
producer_context
schema_version
payload
causation_id  (命令或父事件)
correlation_id (一次学习会话/目标)
```

---

## 3. 关键不变量

1. `TaskCompleted` 的消费者 **不得** 调用 Mastery 更新，除非同时有独立 `EvidenceCreated`。
2. 所有 Mastery 变化必须能指出 `evidence_ids[]`。
3. 事件不可变；补偿用新事件。
4. 重放忽略 AI 原文，只认 committed 命令结果。

---

## 4. 与 Constitution 清单对齐

Constitution/执行指令中的事件均已覆盖，并补充 Goal 风险、计划、诊断、AI 提案生命周期，否则 Hybrid 边界无法审计。
