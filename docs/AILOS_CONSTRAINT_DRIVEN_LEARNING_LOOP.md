# Constraint-Driven Learning Loop

**Status:** Phase 0.5 Canonical  
**废弃：** [AILOS_LEARNING_LOOP.md](./AILOS_LEARNING_LOOP.md) 中的旧主环（Goal→State→Diagnosis→Planning…）。该文件降为历史附录，不得再当内核。

完成任务 ≠ 掌握。打破非约束 ≠ 进步。

---

## 1. 正式闭环

```text
Goal
  → Constraint Identification
  → Critical Learning Chain
  → Planning
  → Learning
  → Assessment
  → Evidence
  → Mastery Update
  → Constraint Recalculation
  → Adaptive Replanning
  → Next Learning Action
```

旧环的 Diagnosis 并入 Constraint Identification。  
旧环的 Student State Update 并入 Mastery Update + Constraint Recalculation。  
PDCA/OODA 的嵌套见 [AILOS_ADAPTIVE_LEARNING_ENGINE.md](./AILOS_ADAPTIVE_LEARNING_ENGINE.md)。

---

## 2. 逐步规格

每步：输入、输出、业务规则、算法、AI、确定性、测试。

### 2.1 Goal

| 项 | 规格 |
|---|---|
| 输入 | 深圳中考日期、年级、北师大版进度、学生声明 |
| 输出 | Active `LearningGoal`（`subject` ∈ `enabled_subjects`）+ Objectives |
| 业务规则 | Goal.subject 必须 ∈ `enabled_subjects` 且对齐 `target_exam`；必须可评估；必须绑定已启用内容包图谱节点。学科启用是产品配置，不是领域禁令。Phase 1 **仅启用** `sz_junior_math` / `shenzhen_zhongkao` |
| 算法 | 状态机；校验 Goal.subject ∈ enabled_subjects（无硬编码学科禁令） |
| AI | 自然语言 → Objective 草案 |
| 确定性 | 激活条件、范围冻结 |
| 测试 | 空 `enabled_subjects` 无法激活；启用集外学科无法激活；无成功标准无法 Achieved |

### 2.2 Constraint Identification

| 项 | 规格 |
|---|---|
| 输入 | Goal、Twin（Mastery/Time/Memory）、图谱 |
| 输出 | 约束集合 + Drum |
| 业务规则 | 只允许一个 Drum；分数公式见约束模型 |
| 算法 | Constraint Engine |
| AI | 解释 Drum，不得改 Score |
| 确定性 | 评分与选型 |
| 测试 | 黄金 Twin → 固定 Drum |

### 2.3 Critical Learning Chain

| 项 | 规格 |
|---|---|
| 输入 | Goal 目标节点、Prerequisite 图、未掌握集合、Drum |
| 输出 | 有序关键链（必经未掌握节点的最长/最紧路径） |
| 业务规则 | 链必须含 Drum 目标（若 Drum 是知识/技能）；链不是教材目录 |
| 算法 | 在依赖图上求目标的前置闭包，按拓扑 + 掌握缺口抽最长关键路径（CCPM 文档） |
| AI | 向学生说明“为什么先学这个” |
| 确定性 | 图算法 |
| 测试 | 用户指定链：整式→因式分解→一元二次方程→坐标系→一次函数→二次函数，在相应缺口下必须被选中或为其子路径 |

### 2.4 Planning

| 项 | 规格 |
|---|---|
| 输入 | 关键链、四类 Buffer、TimeProfile、Waste/Quality 旗标 |
| 输出 | 带缓冲的 LearningPlan（非 Todo List） |
| 业务规则 | 非链任务默认不进主计划；缓冲消耗见 Buffer 模型；OR-Tools 只装时间窗 |
| 算法 | CCPM Planning Engine |
| AI | 解释计划；改时间约束的请求 |
| 确定性 | 缓冲配额、求解可行性 |
| 测试 | 无关键链的计划非法；有 Forgetting Drum 时无 New-only 计划 |

### 2.5 Learning

| 项 | 规格 |
|---|---|
| 输入 | 当前链上 Task、脚手架、认知负荷 |
| 输出 | Activity 流 |
| 业务规则 | 提示升高则不得记 IndependentCorrect；跑去刷非链题记浪费 |
| 算法 | 任务状态机 + Cognitive Engine 负荷门闩 |
| AI | Teacher/Coach/Companion |
| 确定性 | 状态、时长、提示计数 |
| 测试 | 负荷超限可强制休息 |

### 2.6 Assessment

| 项 | 规格 |
|---|---|
| 输入 | 链上节点、能力层、是否总结性（中考模拟） |
| 输出 | AssessmentAttempt |
| 业务规则 | 目的事先声明；总结性限制提示 |
| 算法 | 客观题规则判分；开放题 Hybrid |
| AI | 变式/开放评分提案 |
| 确定性 | 客观分、schema |
| 测试 | 未提交不能 Evaluated |

### 2.7 Evidence

| 项 | 规格 |
|---|---|
| 输入 | 不可变事件 |
| 输出 | committed Evidence |
| 业务规则 | 与 Phase 0 Evidence 模型相同；完成任务不是证据 |
| 算法 | 权重表 |
| AI | 抽取提案 |
| 确定性 | commit |
| 测试 | 重放一致 |

### 2.8 Mastery Update

| 项 | 规格 |
|---|---|
| 输入 | Evidence、BKT、FSRS |
| 输出 | Snapshot |
| 业务规则 | LLM 不写掌握 |
| 算法 | Memory Engine + BKT |
| AI | 解释变化 |
| 确定性 | 更新与快照 |
| 测试 | TaskCompleted 无证据 → 掌握不变 |

### 2.9 Constraint Recalculation

| 项 | 规格 |
|---|---|
| 输入 | 新 Snapshot、时间流逝、考试日 |
| 输出 | 新 Constraint Layer；可能新的 Drum |
| 业务规则 | 每次 MasteryUpdated 或日切必须重算 |
| 算法 | Constraint Engine |
| AI | 解释 Drum 转移 |
| 确定性 | 重算 |
| 测试 | 打破原 Drum 后 is_drum 变化 |

### 2.10 Adaptive Replanning

| 项 | 规格 |
|---|---|
| 输入 | 新 Drum、缓冲颜色、浪费/方差旗标 |
| 输出 | 新计划版本或显式“无需改编”记录 |
| 业务规则 | 缓冲红必须改编；浪费持续必须改编 |
| 算法 | Adaptive Learning Engine（PDCA）+ CCPM |
| AI | 说明为何改计划 |
| 确定性 | 触发条件 |
| 测试 | 缓冲红而无 PlanAdapted/显式记录则失败 |

### 2.11 Next Learning Action

| 项 | 规格 |
|---|---|
| 输入 | 现行计划、Drum、Attention、OODA Orient |
| 输出 | 单一动作（学链上节点 / Recall / 休息 / 设定目标） |
| 业务规则 | 同时只推一个主行动；不得推荐浪费项 |
| 算法 | Decision Engine |
| AI | Companion 话术 |
| 确定性 | 优先级函数（权威见 SCHOOL_CONTEXT §3）：考试→作业→Forgetting/红缓冲→Drum→链 |
| 测试 | 有红 Forgetting Buffer 时不得推荐无关新课 |

---

## 3. 与 Constitution 旧环的映射（兼容阅读）

| Constitution / Phase 0 | Phase 0.5 |
|---|---|
| Knowledge Graph | Critical Learning Chain 的输入 |
| Diagnostic Assessment | Constraint Identification 的证据来源之一 |
| Forgetting Prediction | Forgetting Constraint + Memory Engine |
| Reinforcement | Review Buffer 上的 Recall |
| Transfer / Reassessment | Assessment + Quality |
| Goal Achievement | 关键链闭合且缓冲健康 + 成功标准 |
