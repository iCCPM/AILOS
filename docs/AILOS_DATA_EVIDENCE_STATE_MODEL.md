# Data · Evidence · State 模型

**Status:** Phase 0 Canonical  
本文件定义掌握如何被计算。禁止把 Data、Evidence、State 存成同一张可变表。

---

## 1. 分层

```text
Raw Data (LearningEvent, immutable)
        ↓  extract / validate
Evidence (typed, versioned, weighted)
        ↓  deterministic update
State (Mastery, Knowledge, Skill, Learning)
        ↓  models
Prediction
        ↓  policy
Decision
```

---

## 2. Raw Data

最小字段：

- `event_id`, `student_id`, `type`, `occurred_at`
- `session_id`, `task_id?`, `source`
- `payload`（结构化，禁止自由散文作为唯一载体）
- `content_refs[]`（图/音对象）
- `schema_version`

规则：只追加；更正通过 `EventCorrected` 指向原 ID，不删原事件。

---

## 3. Evidence

最小字段：

- `evidence_id`, `event_ids[]`
- `student_id`, `knowledge_point_ids[]`, `competency`
- `type`（见 Learning Loop）
- `polarity` (+ / − / 0)
- `weight`（0–1，由规则表）
- `validity`（是否独立、是否开卷、是否超时）
- `confidence`（抽取置信）
- `status`: proposed | committed | disputed | superseded
- `algorithm`: `rule:v1` | `bkt:v1` 输入侧

权重原则（MVP 初值，可配置，属 OPEN `OD-EVIDENCE-WEIGHTS` 的默认提案）：

| 类型 | weight |
|---|---|
| IndependentCorrect | 1.00 |
| SpacedCorrect | 1.00 |
| TransferCorrect | 0.95 |
| VariantCorrect | 0.85 |
| ExplanationAdequate | 0.80 |
| ApplicationSuccess | 0.90 |
| ScaffoldedCorrect | 0.35 |
| TimeOnTask | 0.00（不计入掌握） |
| Failure | 1.00（负向） |
| CarelessError（若规则确认） | 0.25 负向 |

---

## 4. State：禁止 `mastery = 80`

Mastery 不是单一标量仪表。对外可以展示一个 **Goal 达成概率**，但内核是向量：

对每个 `(student, knowledge_point)`，**默认 knowledge_point 为 L4**（P1 无 L4 时 `grain=l2_fallback`）：

| 字段 | 含义 | 来源 |
|---|---|---|
| `p_know` | 已学会的概率 | BKT（复用 pyBKT / 标准 4 参数） |
| `retrievability` | 此刻能回忆的概率 | FSRS R |
| `stability_days` | 记忆稳定性 | FSRS S |
| `difficulty` | 该生对该项的难度 | FSRS D |
| `competency[recall..create]` | 能力层覆盖 | 按 Evidence.competency 聚合 |
| `transfer_readiness` | 迁移就绪 | Transfer 类证据 |
| `confidence_of_estimate` | 估计本身的置信 | 样本量/时间 |
| `updated_at`, `snapshot_id` | 审计 | |

**展示用 scalar（非存储真相）** 必须标注公式。提案（待批 `OD-MASTERY-BLEND`）：

```text
display_mastery = 0.45 * p_know
                + 0.35 * retrievability
                + 0.20 * transfer_readiness
```

未达样本下限时，UI 必须显示“证据不足”，而不是 0.00 伪装成精确科学。

### 4.1 Knowledge State

图上每个节点的 `p_know` + 前置闭包满足度。  
禁止树形 rollup 代替图传播。

### 4.2 Skill / Competency State

Bloom 六层独立。Recall 高而 Apply 低是合法状态，必须能驱动不同任务类型。

### 4.3 Learning State

过程态：当前负荷、会话疲劳代理、提示依赖率、跳过率。  
用于 Decision（是否休息），**不直接当作掌握**。

---

## 5. Mastery 更新流水线

```text
Evidence committed
  → Evaluation（类型/权重/绑定校验）
  → Mastery Update（BKT 与/或 FSRS 步进）
  → Mastery Snapshot（不可变）
  → Trend（窗口统计）
  → Twin State 投影
  → 可能的 Plan Adaptation
```

FSRS 步进输入：复习评分（Again/Hard/Good/Easy）由评估规则映射，**不是** LLM 情感。  
BKT 步进输入：对该知识组件的对/错（可含 slip/guess 参数）。

一个 QuestionAttempt 可能：

- 更新 BKT（技能掌握）
- 若该尝试同时是 Recall 卡片，则更新 FSRS
- 两者都写 Snapshot，避免互相覆盖而不留痕迹

---

## 6. 遗忘引擎接口（复用 FSRS）

输入：上次复习时间、评分、已有 D/S、个体参数（可训练）。  
输出：新 D/S、R(t)、下次复习时间。

禁止：自写 Ebbinghaus `R=e^{-t/S}` 作为生产调度器。  
Ebbinghaus 只可出现在说明文案，不出现在内核。

个体参数训练：有足够复习日志后使用官方 optimizer（`fsrs-rs` / binding），属后续 Phase，非 MVP 阻断。

---

## 7. 可测试性

必须具备：

1. 固定参数的 FSRS 单测（对照官方样例）。
2. 固定参数的 BKT 单测（对照 pyBKT 样例）。
3. 事件重放 → Snapshot 字节级或小数容差一致。
4. TaskCompleted 而无 Evidence → Mastery 不变的属性测试。
