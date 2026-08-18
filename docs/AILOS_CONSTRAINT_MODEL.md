# Learning Constraint Model

**Status:** Phase 0.5 Canonical  
**引擎：** Constraint Engine  
**回答：** 学生当前最大的学习约束是什么？

---

## 1. 定义

约束 = 此刻阻止 Goal 达成的最紧资源或最紧能力，而不是“所有缺口的列表”。

TOC 规则：

1. Identify：算出 Drum（最大约束）。
2. Exploit：先用尽现有时间/材料打破 Drum。
3. Subordinate：非约束活动让路（否则记浪费）。
4. Elevate：仅当 Exploit 不够，才增加时间或降低目标。
5. Repeat：打破后立即重算，禁止旧 Drum 惯性。

---

## 2. 约束类型（最小集）

每个约束是结构化对象，不是标签。

| 类型 | 含义 | 观测输入 | 派生标志（例） |
|---|---|---|---|
| Knowledge Constraint | 关键链上未掌握的知识点卡住后继 | Mastery.p_know、前置闭包 | 后继节点不可解锁 |
| Skill Constraint | 知识够但能力层不够（如会算不会证） | competency 向量 | Apply/Analyze 低于目标 |
| Time Constraint | 剩余可用时间 < 关键链 + 缓冲需求 | TimeProfile、考试日 | 求解器不可行 |
| Attention Constraint | 负荷/疲劳/会话中断使有效学习下降 | 会话时长、放弃率、超短会话 | Cognitive Engine 建议停止 |
| Motivation Constraint | 回避关键链（连跳过、只做简单题） | Skip、非链任务偏好 | Engagement 介入，不发积分 |
| Forgetting Constraint | 已掌握节点 R 过低，目标会回退 | FSRS R、到期队列 | 必须插入 Recall |
| Exam Constraint | 中考日期/题型权重使某些节点突然变紧 | 考试日、考点权重 | 提升 Urgency / Goal Dependency |

同一学生可有多条约束实例，**决策只认 Score 最高的一条为 Drum**。并列第一时打破平局：Exam > Time > Forgetting > Knowledge > Skill > Attention > Motivation。

---

## 3. 约束评分

所有因子归一化到 `[0, 1]`。

```text
Constraint Score
  = Impact
  × Urgency
  × Risk
  × Goal Dependency
```

| 因子 | 定义 | 确定性计算（MVP 提案） |
|---|---|---|
| Impact | 不处理该约束，目标掌握闭包损失多大 | 关键链上受阻节点的加权掌握缺口之和 / 链长 |
| Urgency | 时间上有多急 | `1 - remaining_days / horizon_days`，考试日越近越大；遗忘到期则 Urgency ≥ 0.7 |
| Risk | 若不处理，失败概率 | `1 - 预测按期达成概率`；或 R 低于阈值的节点风险 |
| Goal Dependency | 该约束是否在通往 Goal 的必经路径上 | 若在 Critical Learning Chain 上 = 1，否则 ≤ 0.3 |

Score ∈ [0, 1]。Drum = argmax Score。  
AI 可以解释分数，**不能改分数**。

---

## 4. 学生当前最大约束是什么？

运行时答案：

```text
current_drum = ConstraintEngine.identify(twin_version, goal_id)
```

产品层必须能用一句话显示，例如：

> 当前最大约束：Knowledge · 因式分解（卡住一元二次方程 → 二次函数关键链）  
> Score=0.72（Impact 0.9 × Urgency 0.8 × Risk 0.85 × Dep 1.0）

没有 Active Goal 时：最大约束定义为 **Goal Constraint（缺失目标）**，Next Action = 设定目标（`subject` ∈ `enabled_subjects`，对齐 `target_exam`；Phase 1 产品配置为深圳中考数学）。不进入刷题。

---

## 5. 对象字段

```text
ConstraintInstance
  constraint_id
  student_id
  goal_id
  type
  target_ref          # knowledge_point_id / skill_id / time_window / exam_id
  impact, urgency, risk, goal_dependency
  score
  is_drum             # 至多一条为 true
  calculated_at
  twin_version
  algorithm_version   # constraint-score:v1
```

写入 Constraint Layer，属 **Derived State**，可从事件重放。

---

## 6. 业务规则

1. 非 Drum 上的精修，若挤占 Drum 时间，记 `Waste.LowValue`。
2. Forgetting Constraint 为 Drum 时，禁止排关键链上的 New。
3. Time Constraint 为 Drum 时，Elevate 选项只有：加时间、缩 Goal、降缓冲（降缓冲必须记风险）。
4. Attention 为 Drum 时，Next Action 可以是休息；休息不是失败。
5. Exam Constraint 只改变权重，不创造不存在的知识点。

---

## 7. 算法（确定性）

```text
1. 由 Goal + 图谱生成 Critical Learning Chain（见 CCPM 文档）
2. 对 7 类约束各生成 0..n 个实例
3. 算四因子与 Score
4. 选 Drum，写快照
5. 发布 ConstraintRecalculated
```

图遍历与分数：NetworkX + 纯函数。禁止 LLM 指定 Drum。

---

## 8. 测试

- 夹具：给定掌握向量与考试日，Drum 稳定。
- 打破 Drum 后重算，is_drum 必须转移或消失。
- 非链节点高缺口但 Dep=0.2，不得压过链上中等缺口。
- 无 Goal → 不产生学科 Drum。
