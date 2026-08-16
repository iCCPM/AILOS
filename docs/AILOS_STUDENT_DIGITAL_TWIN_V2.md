# Student Digital Twin v2

**Status:** Phase 0.5 Canonical + Phase 0.6 Emotion Layer  
**废弃作为内核：** [AILOS_STUDENT_DIGITAL_TWIN.md](./AILOS_STUDENT_DIGITAL_TWIN.md)（v1）。v1 五层管道保留；v2 增 Constraint Layer；0.6 增 **Emotion Layer**。

---

## 1. 双轴（必须同时成立）

### 轴 A — 认识论（如何知道）

```text
Observed Data
  → Evidence
    → Derived State
      → Prediction
        → Decision
```

v1 的 Data → Evidence → State → Prediction → Decision **整段保留**。

另：AI Interpretation 是平行通道，**不是第五层之后的第六真相**。

```text
Observed Data / Derived State / Prediction
        ↓（只读）
AI Interpretation（解释、话术、草案）
        ↓
不得写回 Mastery / Constraint Score / Buffer 颜色 / EmotionState 五维（仅能提议）
```

### 轴 B — 剖面（看什么）

```text
Student Digital Twin
├── Goal Layer
├── Constraint Layer
├── Knowledge Layer
├── Skill Layer
├── Behavior Layer
├── Emotion Layer         ← 0.6 新增
├── Time Layer
├── Mastery Layer
├── Prediction Layer
└── Decision Layer
```

v1 的 12 个 Constitution Profile 映射到剖面，避免第三套结构：

| v1 Profile | v2 剖面 |
|---|---|
| GoalProfile | Goal Layer |
| KnowledgeProfile | Knowledge Layer |
| CompetencyProfile | Skill Layer |
| BehaviorProfile / MotivationProfile / AIInteraction raw | Behavior Layer |
| TimeProfile | Time Layer |
| MasteryProfile / AssessmentProfile | Mastery Layer |
| ForgettingProfile + 风险 | Prediction Layer + Constraint(Forgetting) |
| LearningHistory | Observed Data（跨层原料） |
| StudentProfile | Goal/Time 的静态字段 + enabled_subjects / target_exam |
| （无） | Emotion Layer |

---

## 2. 四类信息分栏（禁止混写）

| 种类 | 是什么 | 例子 | 谁写 |
|---|---|---|---|
| Observed Data | 发生过的事实 | 作答、跳过、时长、OCR 图 | 事件日志 |
| Derived State | 可重放的计算 | Mastery、Drum、Buffer 颜色 | 引擎 |
| Prediction | 对未来的模型输出 | R(t)、目标达成概率 | 引擎 |
| AI Interpretation | 自然语言/草案 | “你卡在因式分解” | AI，可丢弃 |

Constraint Score、Buffer Consumption、Waste 标签属于 **Derived State**，不是 AI Interpretation。

---

## 3. 各层职责

### Goal Layer

- Active Goal、考试日、成功标准；启用学科来自 profile（Phase 1 **仅启用** sz_junior_math + 深圳中考）。
- Observed：学生设定。Derived：AtRisk/Achieved。

### Constraint Layer

- 全部 ConstraintInstance + 唯一 Drum。
- Derived only。见约束模型。
- **没有这一层，规划必须失败。**

### Knowledge Layer

- 对本图谱节点的缺口、前置闭包满足度。
- 不是教材目录进度条。

### Skill Layer

- Bloom / 几何证明 / 运算 / 建模等能力向量。

### Behavior Layer

- Skip、提示依赖、切换频率、回避关键链。
- 供 Motivation/Attention 约束与浪费检测。
- 不是积分。

### Emotion Layer `[P1 构建]` 最小版

五维 `EmotionState`（各 0–1）：confidence / frustration / anxiety / boredom / engagement。

| 维 | 行为推断（主，确定性） | AI 提议（辅） |
|---|---|---|
| frustration | 短时连续失败、高提示仍错 | 对话挫败话术 |
| anxiety | 考试 48h 内 + 跳过总结性评估 | 焦虑表述 |
| boredom | 绿掌握上连刷、超短会话 | 「没意思」 |
| engagement | 链上任务完成、自愿加时 | — |
| confidence | 独立正确 streak | 自我评价 |

**写入：** 规则引擎根据事件更新；AI 输出 `EmotionProposal`，校验后才 hybrid_commit。禁止 LLM 直接 UPDATE。  
**衰减：** 每个日历日 `value *= 0.85`（向 0.5 回归：`v := 0.5 + (v-0.5)*0.85`），再叠加当日事件。版本 `emotion-rule:v1`。  
**读取：** Companion、Psychologist 只读。  
**Planning：** `frustration≥0.7` 或 `anxiety≥0.7` → 降载（缩短会话、改 Recall/Rest、禁止新开高难 L4）。  
深度情感计算（生理/多模态融合）：`[仅架构占位]`。

### Time Layer

- 可用窗、遵守率、碎片。Observed=声明与实际出勤；Derived=剩余容量。

### Mastery Layer

- p_know、R、S、D、transfer、snapshot。挂载 **L4**（见 Data/Evidence/State）。

### Prediction Layer

- 遗忘、目标风险、任务难度、缓冲消耗预测。

### Decision Layer

- Next Learning Action、是否休息、是否 Elevate 时间。
- Decision Engine 写入决策记录（事件），不是 UI 临时变量。

---

## 4. 所有权

| 层 | 种类 | AI 可写？ | Web 可写？ |
|---|---|---|---|
| Goal 声明字段 | Observed | 草案 | 经 Command |
| Constraint | Derived | 否 | 否 |
| Emotion | Derived | 仅提案 | 否 |
| Knowledge/Skill/Mastery | Derived | 否 | 否 |
| Behavior raw | Observed | 否（只产生交互事件） | 否 |
| Time 声明 | Observed | 否 | 经 Command |
| Prediction | Prediction | 否 | 否 |
| Decision 记录 | Derived | 否 | 否（可拒绝/跳过→新事件） |
| AI Interpretation | AI | 是 | 否 |

重建性：`replay(events) == twin_v2` 必须包含 Constraint Layer 与 Emotion Layer。

---

## 5. 当前最大约束（产品句）

Twin 对外第一问不是“完成了百分之几”，而是：

```text
Goal Layer: 目标是什么？
Constraint Layer: 当前最大约束是什么？
Decision Layer: 因此下一步只做什么？
```
