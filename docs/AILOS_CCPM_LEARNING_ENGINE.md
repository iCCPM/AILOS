# CCPM Learning Engine

**Status:** Phase 0.5 Canonical  
**废弃：** 把 Planning 等同于 `OR-Tools → Task Scheduling`。OR-Tools 降为最后一公里。

计划不是 Todo List。计划是：**关键学习链 + 缓冲 + 可装进时间窗的日程**。

---

## 1. 流水线

```text
Learning Goal
  → Knowledge Graph
  → Prerequisite Dependency
  → Constraint Identification
  → Critical Learning Chain
  → Buffer Allocation
  → OR-Tools Scheduling
  → Learning Plan
```

任一步缺失，计划非法。

---

## 2. Prerequisite Dependency

来源：仅 [SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md](./SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md)。  
边类型以 `Prerequisite` 为调度权威；Successor 派生。

规则：

- 未满足前置闭包的节点不得进入 New 学习（Mastery Learning）。
- 前置“满足”= 该节点 Mastery 达到门槛 **且** 非红 Forgetting Buffer（避免假满足）。

算法：有向无环图上的祖先闭包。环检测失败则内容治理错误，不规划。

---

## 3. Critical Learning Chain

定义：从当前可学前沿到 Goal 目标集合，在未掌握（或遗忘红）子图上的**最紧依赖路径**。

MVP 算法（确定性）：

```text
1. T = Goal 绑定的目标知识点（中考权重加权）
2. P = T 的前置闭包 ∪ T
3. U = { n ∈ P | 未掌握 或 遗忘约束为红 }
4. 在 U 上按 Prerequisite 建子图
5. 关键链 = 加权最长路径
     节点权重 = estimated_learning_time × (1 - display_mastery) × exam_weight
6. 若 Drum 是 Knowledge/Skill 且其 target 不在链上，把 Drum 目标并入并重算
```

链是有序节点，不是日期表。

非法：按教材章节从头排到尾；按“今天想学什么”无链生成。

---

## 4. Buffer Allocation

在链确定后、排程前分配，见 [AILOS_LEARNING_BUFFER_MODEL.md](./AILOS_LEARNING_BUFFER_MODEL.md)。

CCPM 原则：

- **不**把安全时间藏进每个任务（禁止每个任务 ×1.5）。
- 把安全时间集中到 Buffer。
- 用缓冲颜色而不是任务延期来管理风险。

---

## 5. OR-Tools 的合法职责

输入：链上任务的估计时长、依赖顺序、TimeProfile 槽、**School 占用（课表/作业/考试）**、缓冲块（作为占位区间）。学校槽不可被系统 New 挤占。  
输出：槽位赋值或 Infeasible。

禁止 OR-Tools：

- 自己挑知识点
- 用完成最大化当目标函数
- 把非链刷题塞满空隙（空隙优先给 Buffer 或休息）

目标函数提案：最小化“Drum 完成时间”，其次最小化红缓冲暴露。

---

## 6. Learning Plan 结构

```text
LearningPlan
  goal_id
  twin_version
  drum_id
  critical_chain[]          # 有序知识点
  buffers{ review, forgetting, schedule, exam }
  items[]                   # 仅链上或缓冲动作
  solver_status
  version
```

Item 类型：`ChainLearn | Recall | Reassess | BufferProtect | Rest`  
没有 `MiscPractice` 作为默认类型。

---

## 7. 测试

- 缺链 → 计划校验失败。
- 给定依赖夹具与缺口，链必须包含指定最小路径（整式…二次函数）。
- 求解不可行 → Goal AtRisk 或要求 Elevate 时间，不得静默丢掉缓冲。
- 计划项集合 ⊆ 链 ∪ 缓冲动作。
