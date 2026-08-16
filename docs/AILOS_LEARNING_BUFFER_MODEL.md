# Learning Buffer Model

**Status:** Phase 0.5 Canonical

缓冲保护的是 **Goal 与关键链**，不是单个任务的拖延习惯。

---

## 1. 四类缓冲

| Buffer | 保护对象 | 注入什么 | 消耗信号 |
|---|---|---|---|
| Review Buffer | 检索练习容量 | 预留 Recall 时间 | 该做提取却被 New 挤占；计划掌握未兑现 |
| Forgetting Buffer | 已掌握节点的 R | 预留到期复习 | R 低于目标仍未复习 |
| Schedule Buffer | 时间窗冲击（请假、作业爆） | 链尾/周内空槽 | 实际可用时间 < 计划 |
| Exam Buffer | 中考日前的综合/再评 | 考前不可再排新链的保护区 | 总结性评估低于计划掌握 |

---

## 2. 消耗公式

```text
Buffer Consumption
  = Planned Mastery
  - Actual Mastery
```

定义（必须可计算）：

| 符号 | 定义 |
|---|---|
| Planned Mastery | 本缓冲保护窗口开始时，计划在窗口结束应达到的链（或保护集）掌握闭包均值 |
| Actual Mastery | 窗口当前的实际掌握闭包均值（同一节点集合、同一 blend 版本） |
| Consumption | 差值；**正值 = 落后 = 在吃缓冲** |

对 Forgetting Buffer，Planned Mastery 用计划保持的 Retrievability；Actual 用当前 R。  
对 Schedule Buffer，将掌握差映射为时间：`time_shortfall / schedule_buffer_minutes` 作为归一化消耗（并行指标），但**官方颜色仍用掌握差**，时间差作为辅助。

Consumption 归一化：

```text
consumption_ratio = clamp(Consumption / buffer_budget, 0, 1)
```

`buffer_budget` = 该缓冲对应的计划掌握安全裕度（例如 0.15）。OPEN：`OD-BUFFER-BUDGET`。

---

## 3. 绿 / 黄 / 红

| 颜色 | consumption_ratio | 系统行为 |
|---|---|---|
| Green | < 1/3 | 不打断关键链；可维持 |
| Yellow | 1/3 – 2/3 | 限制非链活动；Next Action 偏向缓冲保护 |
| Red | > 2/3 | **必须** Adaptive Replanning；Drum 重算；禁止新开非 Drum 节点 |

颜色是 Derived State，写入 Twin，可重放。

---

## 4. 分配（与 CCPM）

MVP 提案（可配置）：

- Review Buffer：每周可用学习时间的 20%
- Forgetting Buffer：FSRS 到期估计时长 + 10%
- Schedule Buffer：每周可用时间的 15%
- Exam Buffer：中考前 21 天，每日至少一块总结性/综合，禁止只排 New

任务级不得再各加 50% 水分。

---

## 5. 业务规则

1. 四个缓冲独立着色；任一红即触发重规划。
2. 学生 Skip 链上任务：增加 Schedule 或 Review 消耗（按 Skip 类型）。
3. 休息因 Attention Constraint：不记为浪费，可记 Schedule 消耗。
4. 缓冲不是“自由刷题时间”。

---

## 6. 测试

- 计划掌握 0.8、实际 0.5、budget 0.15 → 红。
- 仅任务完成而掌握不变 → Consumption 上升。
- 颜色计算不调用 LLM。
