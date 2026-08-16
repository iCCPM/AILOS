# Mistake Engine

**Status:** Phase 0.6 Canonical  
**标签：** `[P1 构建]`  
**不重建：** 实体与强制闭环仍以 [AILOS_DOMAIN_MODEL.md](./AILOS_DOMAIN_MODEL.md) §2.11 / §3 为权威。  
**error_type 8 类枚举权威：本节 §2。** 根因、变式、复测与 Recurring 亦在本文。

---

## 1. 闭环（引用，不另定义）

```text
失败 Attempt 或拍照
  → Mistake
  → OCR（PaddleOCR）
  → AI 分析提议
  → 分类 + 知识点（校验后 commit）
  → 变式
  → MistakeReview 任务
  → Reassessment
  → Evidence
  → Mastery
```

未再评不得 Resolved。仅收藏不合格。

---

## 2. 错误分类学（`error_type` 权威）

落账枚举固定为下列 **8 值**。校验器只接受此表；AI 提议必须映射到其中之一后才能 commit。

| error_type | 中文名 | 判定标准（同时满足才可标此值） |
|---|---|---|
| Knowledge | 概念性错误 | 该 L4 概念或定理用错/缺失；换数后仍会以同一错误概念失败 |
| Calculation | 计算性错误 | 列式与方法正确，算术、符号、移项或运算步骤出错 |
| Reading | 审题性错误 | 漏读、误读条件、问法或单位，导致建错模型；概念本身未暴露 |
| Careless | 粗心错误 | 已知会做且过程骨架正确，出现抄错、看错、书写笔误；不得在未绑 L4 时单独使用 |
| Logic | 逻辑性错误 | 推理链断裂、充要条件混淆、分类讨论不全 |
| Method | 方法性错误 | 选错解法或公式适用条件，但不是单纯算错 |
| Expression | 表达性错误 | 结论或书写不规范（几何书写、方程设元、单位）导致失分，思路基本对 |
| Transfer | 迁移性错误 | 在熟悉题型会、换情境或表征后不会；同 L4 技能未迁移 |

规划与变式使用 5 个根因族（由上表推导，可覆写并记审计）：

| 根因族 | 包含 error_type | 变式策略 |
|---|---|---|
| 概念性 | Knowledge | 先概念判别再计算；禁止只改数字 |
| 计算性 | Calculation | 同结构换数；保留概念骨架 |
| 审题性 | Reading, Careless | 条件改写、单位/问法干扰项 |
| 策略性 | Logic, Method, Expression | 换解法或强制写步骤 |
| 迁移性 | Transfer | 新情境，同 L4 技能 |

AI 提议 `error_type` + `root_family`；确定性校验枚举后才 commit。学生可确认。

---

## 3. 根因分析协议

```text
1. 绑定 L4（无 L4 则暂挂 L2，标记 incomplete_tag）[P1 构建]
2. 选择 error_type（8 选 1）
3. 选择 root_family（由上表推导，可覆写并记审计）
4. 记录 misconception_note（可选，AI 草案）
5. 若置信 < 0.6 → Disputed，不进入变式调度
```

禁止：只打「粗心」而不绑 L4（Careless 也要有节点，否则无法复测）。

---

## 4. 变式生成规则

优先级：题库同 L4 + 同根因族 → 结构仿写 → Examiner/Generating 草案。

| 规则 | 要求 |
|---|---|
| 同技能 | 变式必须共享原题 L4 |
| 抗记忆 | 数字/情境/问法至少改两项 |
| 族匹配 | 概念性变式不得退化成纯计算 |
| 脚手架 | 首次变式允许 1 级提示；复测必须 0 级才算独立 |
| QA | 走 Content Engine 流水线后才用于 Recurring 以外的入库；一次性私有变式可跳过公共入库但必须 schema 校验 |

---

## 5. 复测调度（衔接 FSRS）

- 变式练习成功 → 记 VariantCorrect（或 ScaffoldedCorrect）。
- **掌握验证复测**单独入 FSRS 队列：卡片粒度 = `(student, L4, competency)`，与 Memory Engine 一致。
- 间隔：首次复测用 FSRS 给出的 due，不得「隔天固定」。
- 复测评分映射 Again/Hard/Good/Easy ← 评估规则，不是情绪。

---

## 6. 掌握验证阈值

Resolved 当且仅当（确定性）：

```text
同 L4 上存在：
  1 次独立变式正确（脚手架=0）
  AND 1 次间隔后复测正确（SpacedCorrect 或 FSRS Good/Easy）
  AND 无未关闭的同 Pattern Recurring
```

未达阈值保持 Reassessed / VariantScheduled。

---

## 7. Recurring 升级

```text
同 (student, L4, root_family) 在窗口 14 天内 Resolved 后又失败
  → Recurring
  → 强制回到概念性诊断（即使表面是计算）
  → Constraint 可升为 Skill/Knowledge Drum
  → 增加 Review Buffer 消耗
```

连续 Recurring ≥ 2：禁止继续同质刷题（Waste.RepeatError），必须 Teacher 概念课或降 L4 前置。

---

## 8. 测试

- 无再评不能 Resolved。
- 未绑知识点不能 Classified commit。
- 复测未到期不得用「再刷一张」冒充 SpacedCorrect。
- Recurring 触发后计划含概念任务。
