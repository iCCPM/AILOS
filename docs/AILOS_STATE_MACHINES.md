# 状态机

**Status:** Phase 0 Canonical

非法迁移必须抛领域错误，并由 API 映射为 409/422，而不是前端改库。

---

## 1. Goal

```text
Draft → Active → Paused → Active
               → AtRisk → Active
               → Achieved
               → Abandoned
Paused → Abandoned
AtRisk → Abandoned
Draft → Abandoned
```

| 状态 | 含义 | 进入条件 |
|---|---|---|
| Draft | 不完整 | 创建 |
| Active | 正在追求 | 有成功标准 + 绑定知识域 + TimeProfile 可用 |
| Paused | 学生主动暂停 | 学生命令；遗忘引擎仍可提醒 OPEN `OD-PAUSE-FSRS` |
| AtRisk | 预测无法按约束达成 | 确定性风险规则 |
| Achieved | 成功标准被 Evidence 满足 | 总结性证据 + 掌握阈值 + 必要 Transfer（若配置） |
| Abandoned | 放弃 | 学生命令 |

**Achieved 禁止条件：** 仅全部任务 Completed。

---

## 2. LearningTask

```text
Planned → Available → InProgress → Completed
                    → Skipped
                    → Expired
InProgress → Expired
InProgress → Skipped（需确认）
```

| 状态 | 含义 |
|---|---|
| Planned | 在某版计划中，时间未到 |
| Available | 时间窗到达，可开始 |
| InProgress | 进行中 |
| Completed | 过程结束 |
| Skipped | 学生跳过 |
| Expired | 窗口结束未完成 |

Completed 后若需再练：创建 **新 Task**，不复活旧任务（审计更清晰）。

---

## 3. Assessment

```text
Created → Started → Submitted → Evaluated
Started → Expired（可选）
Submitted → Disputed → Evaluated（复评）
```

执行指令给出 Created/Started/Submitted/Evaluated。补充 Disputed 以支持 AI 评分。

| 状态 | 允许脚手架 |
|---|---|
| 诊断/形成性 | 按设计 |
| 总结性 | 默认 0；违规则 Attempt 降权 |

---

## 4. Mistake

```text
Detected → OcrDone → Classified → VariantScheduled → Reassessed
Reassessed → Resolved
Reassessed → Recurring → VariantScheduled
Classified → Disputed → Classified
```

---

## 5. Evidence

```text
Proposed → Committed → Superseded
Proposed → Rejected
Committed → Disputed → Superseded
```

---

## 6. Mastery（不是枚举状态机）

禁止：

```text
mastery = 80
```

或 `Unknown/Known` 两格。

合法生命周期是 **流水线**：

```text
Evidence
  → Evaluation
  → Mastery Update (BKT/FSRS/blend)
  → Mastery Snapshot (immutable)
  → Trend (read model)
```

对外展示的“掌握/未掌握”只是阈值视图，必须显示连续值与证据数。

---

## 7. Plan

```text
Solving → Active → Adapted（新版本 Active，旧 Superceded）
Solving → Failed（不可行，回 Goal AtRisk 或要求改时间）
```

---

## 8. 测试

每个迁移一张表驱动测试：合法样例 + 非法样例。  
Goal Achieved 必须用“任务全完成但无掌握证据”作为 **反向验收**。
