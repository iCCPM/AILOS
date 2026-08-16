# Student Digital Twin（v1，历史）

**Status:** SUPERSEDED by [AILOS_STUDENT_DIGITAL_TWIN_V2.md](./AILOS_STUDENT_DIGITAL_TWIN_V2.md)

v1 的 Data→Evidence→State→Prediction→Decision **被 v2 保留为认识论轴**。  
v1 缺少 Constraint Layer，不得再当规划输入的完整 Twin。

---

**Constitution:** Student Digital Twin 是整个系统最重要的概念。

孪生不是“用户表加标签”，而是五层可计算模型。层与层不得混写。

```text
Raw Data
  → Evidence
    → State
      → Prediction
        → Decision
```

---

## 1. 五层模型

### 1.1 Raw Data（发生了什么）

不可变、只追加。来源包括：

- 学习行为（打开、暂停、跳过、注视时长——若有）
- 答题与重试
- 错题图像/语音
- 考试与作业
- 学习时间与会话
- 任务生命周期
- AI 对话与工具调用
- 图片、语音原始对象存储引用

存储形态：`LearningEvent` + 对象存储。  
**谁可写：** 系统采集器。学生不能改历史。  
**谁可读：** 证据管道、审计。

### 1.2 Evidence（这意味着什么学习）

从 Raw Data 提炼的、带类型与效度的断言。例：

| Evidence 类型 | 典型来源 | 对 Mastery 的含义 |
|---|---|---|
| IndependentCorrect | 无提示作答正确 | 强正证据 |
| ScaffoldedCorrect | 提示后正确 | 弱正；独立掌握不足 |
| VariantCorrect | 变式题正确 | 抗记忆化 |
| TransferCorrect | 新情境正确 | 迁移 |
| SpacedCorrect | 间隔后正确 | 抗遗忘 |
| ExplanationAdequate | 能讲解 | 理解层 |
| ApplicationSuccess | 应用任务 | 应用层 |
| KnowledgeError 等 | 错题引擎 | 负证据 + 模式 |
| TimeOnTask | 时长 | **不能单独证明掌握** |

**谁可写：** Evidence 服务（规则 + 可选 AI 抽取）。  
AI 抽取必须产出 `proposal`，确定性校验后才 `committed`。

### 1.3 State（当前是什么）

由 Evidence 推导的可复现状态，对应 Constitution 的 Profile 切片：

| Profile | State 内容 | 更新者 |
|---|---|---|
| StudentProfile | 学段、学科偏好、语言、无障碍 | 学生/监护（非掌握字段） |
| TimeProfile | 可用时间窗、碎片、冲突、历史守时 | Time Budget Engine |
| GoalProfile | 活跃目标、进度风险 | Goal 上下文 |
| KnowledgeProfile | 各 KnowledgePoint 掌握与缺口 | Mastery |
| CompetencyProfile | Bloom 各层能力向量 | Mastery |
| MasteryProfile | 连续掌握、快照、趋势 | Mastery Engine |
| MotivationProfile | 代理指标：自主选择率、负荷、回避 | Analytics（非积分） |
| BehaviorProfile | 跳过、超时、提示依赖 | Analytics |
| AssessmentProfile | 评测信效度、作弊风险代理 | Assessment |
| LearningHistory | 事件索引，非第二真相 | 投影 |
| ForgettingProfile | FSRS D/S/R、到期队列 | Forgetting Engine |
| AIInteractionProfile | 角色使用、提示依赖、幻觉纠正次数 | AI 上下文只读投影 |

State 必须版本化。读取 Planning 时钉死一个 `twin_version`。

### 1.4 Prediction（将会怎样）

确定性模型输出，可带置信区间：

- 遗忘风险（1 − Retrievability）
- 掌握风险（长期无法达阈值）
- 目标风险（在截止日前达不成）
- 未来表现（下一次同类评估的期望）
- 任务难度匹配（相对 Twin）

禁止：LLM 直接给出“该生 80% 会忘”并写入库。LLM 可以解释预测。

### 1.5 Decision（下一步做什么）

唯一面向执行的输出：`Next Action`（含“休息/停止”）。

决策函数是确定性的；AI 只包装沟通。

---

## 2. 与 Constitution 剖面的关系

Constitution 列出的 12 个 Profile **全部是 Twin 的切片**，不是 12 张可以各自手写的“用户属性表”。

```text
StudentDigitalTwin
├── Raw Data  → LearningHistory, AIInteraction raw, Behavior raw
├── Evidence  → Assessment artifacts, Mistake evidence
└── State/Prediction/Decision
    ├── StudentProfile, TimeProfile, GoalProfile
    ├── KnowledgeProfile, CompetencyProfile, MasteryProfile
    ├── MotivationProfile, BehaviorProfile, AssessmentProfile
    └── ForgettingProfile, AIInteractionProfile
```

---

## 3. 所有权与写入规则

| 层 | Owner Context | 学生可改？ | AI 可改？ |
|---|---|---|---|
| Raw Data | Learning / AI（事件） | 否 | 否（只能产生新事件） |
| Evidence | Mastery/Evidence | 可申诉 → 新版本 | 只能 proposal |
| State | 各引擎投影 | 仅 Profile 中非掌握字段 | 否 |
| Prediction | Mastery / Forgetting / Goal | 否 | 否 |
| Decision | Planning | 可拒绝/跳过（产生事件） | 否 |

Web **禁止** 直接 UPDATE `mastery` / `gap` / `plan` 内核字段。只能发命令（Command）→ 领域。

---

## 4. 重建性

Twin 必须满足：

```text
replay(events[0..n]) == state_n
```

测试：黄金事件日志 → 快照比对。这是 Mastery 与 Twin 的验收铁律。

---

## 5. 不是数字孪生的东西

- 营销用户画像
- 性格测试标签（可用作 Motivation 弱先验，不得当掌握）
- LLM 一段“学生总结”（那是解释层）
- 完成率仪表盘
