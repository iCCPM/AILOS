# Waste Detection Engine

**Status:** Phase 0.5 Canonical  
**理论：** Lean（价值=对打破 Drum / 推进关键链 / 保护缓冲有贡献的学习）

---

## 1. 学习浪费目录

| 浪费 | 定义 | 观测 | 处置 |
|---|---|---|---|
| 重复刷题 | 已高掌握且 R 绿的节点上继续大量同质题 | 同节点独立正确连续 ≥ N 且不在缓冲保护集 | 拦截；记 OverPractice |
| 重复犯错 | 同一 MistakePattern 反复出现无变式/再评 | 同 error_type+kp 失败 ≥ N | 强制 Mistake 闭环，禁止换新题逃避 |
| 过度学习 | 超过 ZPD 上沿或已达目标阈值仍加码 | display_mastery≥θ 且非遗忘红 | 与重复刷题合并处理 |
| 频繁切换 | 会话内知识点切换过高，无交错策略 | 切换次数 / 活动数 > τ 且非 Interleaving 计划 | 锁回 Drum |
| 等待 | 卡在未识别约束上空转（无 Next Action / 等 AI） | 空闲或阻塞时长 | 升级约束识别；技术等待记系统质量问题 |
| 无效训练 | 看讲解/抄答案/有提示却当掌握 | 仅讲解事件、Scaffolded 当独立 | 权重 0；若当掌握则 QA 失败 |
| 低价值学习 | 不在关键链、不保护缓冲、不是 Drum | 任务节点 ∉ 链 ∪ 缓冲集 | 默认拒绝进入计划 |

对应 Lean：缺陷、过量生产、多余加工、动作浪费、等待。不引入库存/运输的生硬比喻。

---

## 2. 引擎

```text
Waste Detection Engine
  输入：事件流、Drum、Chain、Buffers、Mastery
  输出：WasteLabel[]（Derived）
  不写：Mastery
  可影响：Decision（拒绝 Next Action）、Quality 旗标
```

标签字段：`type, severity, event_ids, node_id?, created_at, algorithm_version`。

---

## 3. 规则（确定性 MVP）

提案阈值（OPEN `OD-WASTE-THRESHOLDS`）：

- N_overpractice = 5（绿掌握下连续同质正确）
- N_repeat_error = 3
- θ_overlearn = 0.85 且 R>0.8
- τ_switch = 0.6

AI 可提示“这像无效训练”，不能单独打标签。

---

## 4. 测试

- 链外刷题 → LowValue。
- 高掌握绿 R 连刷 → OverPractice，且不得升 Mastery。
- 计划内 Interleaving 切换不记频繁切换。
