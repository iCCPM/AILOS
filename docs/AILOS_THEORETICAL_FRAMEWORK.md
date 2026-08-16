# AILOS 统一理论框架

**Status:** Phase 0.5 Canonical  
禁止理论综述、学科史、论文体。本文件只回答：每个理论在系统里解决什么、由谁执行。

---

## 1. 一句话总装

```text
TOC 找出当前最大约束
  → CCPM 沿关键链分配稀缺时间并设置缓冲
    → Lean 去掉不在约束/关键链上的浪费
      → Six Sigma / TQM 降低掌握与表现的波动
        → PDCA 按周期改进系统规则
          → OODA 在每次证据后实时改下一步
            → Cognitive / Memory 保证“人能学会且不遗忘”
              → Game Design 保证学生愿意执行关键链（禁止积分徽章签到）
```

学习科学不再单独当“规划器”。它提供**认知可行性**；TOC/CCPM 提供**优先级与时间结构**。

---

## 2. 理论 → 问题 → 机制 → 引擎

| 理论 | 核心问题 | 系统机制 | 对应引擎 |
|---|---|---|---|
| TOC | 当前最大的约束是什么？ | Constraint Identification + Exploit/Subordinate/Elevate | Constraint Engine |
| CCPM | 如何分配有限时间？ | Critical Learning Chain + Buffer Allocation | Planning Engine（CCPM，OR-Tools 只做末段排程） |
| Lean | 哪些学习行为属于浪费？ | Waste Detection | Waste Detection Engine |
| Six Sigma | 为什么学习结果不稳定？ | Variance Analysis | Quality Engine |
| TQM | 如何保证全过程质量？ | Quality Assurance（证据、评估、内容准入） | QA Engine（Quality Engine 的全过程面） |
| PDCA | 如何持续改进？ | Continuous Improvement（规则/阈值版本化） | Adaptive Learning Engine |
| OODA | 如何进行实时决策？ | Decision Loop | Decision Engine |
| Cognitive Science | 人如何学习？ | Cognitive Modeling（负荷、ZPD、迁移） | Cognitive Engine |
| Memory Science | 如何避免遗忘？ | Spaced Repetition（FSRS） | Memory Engine |
| Game Design | 如何提高学习参与度？ | Motivation（Flow / SDT，无积分） | Engagement Engine |

引擎是**逻辑能力**，不是十个微服务。实现时可同进程，但写入权与测试必须分开。

---

## 3. 引擎契约（最小）

每个引擎必须声明：

| 字段 | 要求 |
|---|---|
| 输入 | 只读哪些 Twin 层 / 事件 |
| 输出 | 何种对象（约束、链、缓冲、浪费标签、方差、决策） |
| 写内核？ | 默认否；Constraint / Mastery / Plan 的落账必须确定性 |
| AI | 只解释或提议 |
| 测试 | 夹具可重放 |

### Constraint Engine

- 输入：Goal、图谱、Mastery、Time、FSRS、Motivation 代理、考试日。
- 输出：约束集合 + **单一 Drum（当前最大约束）** + Constraint Score。
- 写：Constraint Layer 快照（派生状态，可重建）。

### Planning Engine（CCPM）

- 输入：Drum、关键链、缓冲策略、TimeProfile。
- 输出：带缓冲的 Learning Plan。
- 禁止：无关键链的任务列表。
- OR-Tools：只把链上任务装进时间窗，不决定优先级。

### Waste Detection Engine

- 输入：行为事件、当前 Drum、关键链、Mastery。
- 输出：浪费类型标签（不直接改 Mastery）。
- 决策：Decision Engine 可拒绝“浪费型 Next Action”。

### Quality Engine / QA Engine

- 输入：Mastery/Retention/Performance/Error 时间序列。
- 输出：方差指标、失控旗标、标准化建议。
- QA：内容与评分准入（题目绑定、评估目的、证据效度）。

### Adaptive Learning Engine

- PDCA：Plan/Do/Check/Act 作用在**规则与计划版本**，周期 ≥ 一个 StudySession 或一日。
- 与 OODA 的分工：PDCA 改系统，OODA 改下一步。

### Decision Engine

- OODA：Observe 事件 → Orient Twin+Constraint → Decide Next Action → Act。
- 输出唯一 Next Learning Action（或休息）。

### Cognitive Engine

- 负荷预算、脚手架层级、交错、ZPD 难度带。
- 不调度时间（那是 CCPM）。

### Memory Engine

- FSRS。服务 Forgetting Constraint 与 Review/Forgetting Buffer。

### Engagement Engine

- 可见约束与缓冲颜色、自主选择（在链约束内）、Companion。
- 禁止签到/积分/徽章。

---

## 4. 与 Phase 0 科学蓝图的关系

[AILOS_LEARNING_SCIENCE_BLUEPRINT.md](./AILOS_LEARNING_SCIENCE_BLUEPRINT.md) **保留**为认知/记忆/教育心理/游戏机制细则。  
本文件是**总装图**：那些机制必须服从约束与关键链，否则视为浪费。

---

## 5. 非约束优化禁令（TOC）

禁止单独优化：

- 任务完成数
- 刷题量
- 非关键链节点的掌握精修
- DAU / 时长

允许优化：

- Drum 的打破速度
- 关键链缓冲健康（绿/黄/红）
- 目标风险下降
- 掌握波动下降
