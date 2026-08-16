# Adaptive Learning Engine（PDCA × OODA）

**Status:** Phase 0.5 Canonical

PDCA 改进**系统与计划版本**。  
OODA 决定**此刻下一步**。  
二者共用 Twin，不得各写一套状态。

---

## 1. 融合环

```text
Goal
  → Plan                 # PDCA.P / CCPM 计划
  → Learn                # PDCA.D
  → Assess               # PDCA.C 的测量入口
  → Observe              # OODA.O  新事件
  → Evidence
  → Orient               # OODA.O  Twin + Constraint + Buffer + Waste + Quality
  → Digital Twin
  → Decide               # OODA.D  Next Learning Action
  → Next Learning Action
  → Act                  # OODA.A  执行
  → Adaptive Replanning  # PDCA.A  必要时出新计划版本
```

对应约束环：Orient 包含 Constraint Recalculation；Adaptive Replanning 即闭环后段。

---

## 2. 时间尺度

| 环 | 触发 | 允许改什么 |
|---|---|---|
| OODA | 每个 Evidence / 会话事件 / 注意力旗标 | Next Action、休息、拒绝浪费 |
| PDCA | 日切、缓冲变色、Drum 转移、质量失控 | 计划版本、缓冲配额、阈值建议（阈值改动需版本号） |

禁止 OODA 每题重排整周计划（抖动）。重排属 PDCA。

---

## 3. 算法

**Orient（确定性）：** 读最新 Twin 九层 + 四缓冲颜色 + Drum + 浪费/质量旗标。  
**Decide：**

```text
if 无 Active Goal → 设定目标
else if Attention Drum → Rest
else if 任一 Buffer Red → 缓冲保护动作
else if Forgetting Drum → Recall
else → 关键链上 Drum 或下一未掌握节点
```

**Act：** 只启动一个 Task/Rest。  
**Adaptive Replanning：** 若 Decide 连续命中“计划与 Drum 不一致”或缓冲红 → 跑 CCPM 出新版本。

AI：解释 Orient/Decide；不选 Drum。

---

## 4. 测试

- 同事件序列 → 同 Decide（钉版本）。
- 单次错题不触发整周重排；缓冲红必须触发重排或显式记录。
- Decide 输出必须引用 drum_id 与 twin_version。
