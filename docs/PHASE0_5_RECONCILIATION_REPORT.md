# Phase 0.5 Architecture Reconciliation Report

**状态：PHASE 0.5 已被 Phase 0.6 部分修订（学科启用读法、内容引擎、Twin 情绪层）**  
**现行 Freeze：** [PHASE0_6_RE_AUDIT_REPORT.md](./PHASE0_6_RE_AUDIT_REPORT.md)  
**禁止进入 Phase 1。禁止写代码。**

---

## 1. 当前架构与 TOC 的冲突

| Phase 0 | 冲突 | 0.5 处理 |
|---|---|---|
| Diagnosis 输出“缺口集合”并当优先级 | TOC 只要 **一个 Drum**；优化非约束是浪费 | Constraint Engine + Score；缺口只是约束实例原料 |
| Twin 无 Constraint Layer | 规划看不到“最大约束” | Twin v2 新增该层 |
| 主指标易滑向掌握均值/完成率 | TOC 禁止优化非约束 | 对外第一问改为 Drum |
| Task Scheduler 填满时间 | 填满非约束槽 = 局部最优 | 空隙给缓冲或休息 |

---

## 2. 当前架构与 CCPM 的冲突

| Phase 0 | 冲突 | 0.5 处理 |
|---|---|---|
| `OR-Tools → Task Scheduling` 即 Planning | 求解器当大脑，产出 Todo List | OR-Tools 只装关键链+缓冲 |
| 无 Critical Learning Chain | 按目录或全缺口铺任务 | 依赖图最长紧路径 |
| 无 Learning Buffer | 安全时间藏在每个任务里或没有 | 四类集中缓冲 + 绿黄红 |
| Recall 优先是启发式 | 未与链/缓冲消费统一 | Forgetting Buffer + Forgetting Constraint |

---

## 3. 新的理论框架

见 [AILOS_THEORETICAL_FRAMEWORK.md](./AILOS_THEORETICAL_FRAMEWORK.md)。  
TOC/CCPM/Lean/σ/TQM/PDCA/OODA 与认知/记忆/游戏机制总装；学习科学服从约束与关键链。

---

## 4. 新的 Learning Loop

见 [AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md](./AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md)。

```text
Goal → Constraint Identification → Critical Learning Chain
 → Planning → Learning → Assessment → Evidence
 → Mastery Update → Constraint Recalculation
 → Adaptive Replanning → Next Learning Action
```

旧环 [AILOS_LEARNING_LOOP.md](./AILOS_LEARNING_LOOP.md) **废弃为主环**。

---

## 5. Constraint Model

见 [AILOS_CONSTRAINT_MODEL.md](./AILOS_CONSTRAINT_MODEL.md)。

七类：Knowledge / Skill / Time / Attention / Motivation / Forgetting / Exam。  
`Score = Impact × Urgency × Risk × Goal Dependency`。  
**学生当前最大约束 = Score 最高且 `is_drum=true` 的实例**（无 Goal 则为“缺失目标”）。

---

## 6. CCPM Learning Engine

见 [AILOS_CCPM_LEARNING_ENGINE.md](./AILOS_CCPM_LEARNING_ENGINE.md)。

Goal → 图谱 → 前置依赖 → 约束识别 → 关键链 → 缓冲 → OR-Tools → 计划。

---

## 7. Buffer Model

见 [AILOS_LEARNING_BUFFER_MODEL.md](./AILOS_LEARNING_BUFFER_MODEL.md)。

Review / Forgetting / Schedule / Exam。  
`Consumption = Planned Mastery − Actual Mastery`。绿 <1/3，黄 1/3–2/3，红 >2/3。

---

## 8. Waste Detection Model

见 [AILOS_WASTE_DETECTION_ENGINE.md](./AILOS_WASTE_DETECTION_ENGINE.md)。

重复刷题、重复犯错、过度学习、频繁切换、等待、无效训练、低价值学习。

---

## 9. Quality Engine

见 [AILOS_QUALITY_ENGINE.md](./AILOS_QUALITY_ENGINE.md)。

Mastery / Retention / Performance / Error 四方差。  
降波动：只打 Drum、标准化评估、证据效度、间隔再评、错题闭环、负荷门、内容 QA。禁止靠多刷降方差。

---

## 10. PDCA / OODA Model

见 [AILOS_ADAPTIVE_LEARNING_ENGINE.md](./AILOS_ADAPTIVE_LEARNING_ENGINE.md)。

OODA 改下一步；PDCA 改计划/规则版本。禁止每题重排整周。

---

## 11. 深圳初中数学知识图谱

见 [SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md](./SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md)。

L1：数与代数、函数、图形与几何、统计与概率、数学建模、中考专题。  
L2 已按课标 2022 + 北师大版 2024 + 深圳中考列出。插件 `sz_junior_math`。

---

## 12. 深圳初中数学依赖图

见 [SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md](./SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md)。

强制夹具链：整式 →（乘除）→ 因式分解 → 一元二次方程 → 坐标系 → 一次函数 → 二次函数。  
另含代数/函数/几何/统计主链。必须 DAG。

---

## 13. Content Strategy

见 [SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md](./SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md)。

| 问 | 答 |
|---|---|
| 课标 | 义务教育数学课程标准（2022） |
| 教材 | 北师大版（对照，不入库全文） |
| 知识点 | 本图谱人工治理 |
| 题库 | 原创为主 + 公开深圳中考真题 + AI 草案过审 |
| 错题 | 学生 Attempt 与拍照，私有 |

**OD-CONTENT 关闭。**

---

## 14. 修改的文档

| 文档 | 修改 |
|---|---|
| `README.md` | 范围冻结；阶段改为 0.5 |
| `docs/INDEX.md` | 新阅读顺序 |
| `docs/GLOSSARY.md` | TOC/CCPM/Buffer/Waste/Plugin |
| `docs/TRACEABILITY.md` | T-TOC1 等 |
| `docs/AILOS_PRODUCT_MODEL.md` | 范围、主环 |
| `docs/AILOS_PHASE0_DECISIONS.md` | 关闭 OD-PERSONA/CONTENT |
| `docs/AILOS_DOMAIN_MODEL.md` | Constraint/Chain/Buffer |
| `docs/AILOS_BOUNDED_CONTEXTS.md` | Constraint 上下文 |
| `docs/AILOS_EVENT_MODEL.md` | 约束/缓冲/浪费事件 |
| `docs/AILOS_DETERMINISTIC_AI_BOUNDARY.md` | 新确定性能力 |
| `docs/PHASE0_COMPLETION_REPORT.md` | 指向本报告 |
| `docs/AILOS_LEARNING_LOOP.md` | 标 SUPERSEDED |
| `docs/AILOS_STUDENT_DIGITAL_TWIN.md` | 标 SUPERSEDED |

新建：理论框架、约束环、约束模型、Twin v2、CCPM、Buffer、Waste、Quality、Adaptive、三份深圳数学文档、Amendment 001、本报告。

---

## 15. 废弃的文档（内核地位）

| 文档 | 处置 |
|---|---|
| `AILOS_LEARNING_LOOP.md` 作为主环 | **废弃**；留历史附录 |
| `AILOS_STUDENT_DIGITAL_TWIN.md`（v1 完整定义） | **废弃**；五层管道并入 v2 |
| Phase 0 中“OR-Tools = Planning Engine” | **废弃** |
| Phase 0 中“通用知识图谱 / 待定 K-12” | **废弃** |
| Phase 0 的 20 个 TP 原文 | **未冻结**；必须按约束/CCPM/深圳数学修订后才能开工（不在本阶段执行） |

未整文件删除，避免断链；以 SUPERSEDED + INDEX 为准。

---

## 16. OPEN DECISION（修订后）

### 已关闭

- OD-PERSONA（范围）→ 深圳初中生
- OD-CONTENT → Content Strategy
- 学科范围 / 教材优先 / 考试目标 → Amendment 001

### 仍阻断 Phase 1 **编码开工**（工程，非范围）

- **OD-REUSE** 复用引擎政策（FSRS/BKT/OCR/OR-Tools）
- **OD-STACK** Python API + TS Web 提案

### 不阻断开工、需钉版本

- OD-MASTERY-BLEND、OD-EVIDENCE-WEIGHTS、OD-FSRS-GRAIN、OD-TARGET-R
- OD-PAUSE-FSRS、OD-BUFFER-BUDGET、OD-WASTE-THRESHOLDS、OD-QC-LIMITS
- OD-ITEM-VOLUME（最小内容包以上）
- OD-PARENT / OD-TEACHER / OD-MVP-VOICE（仍默认不做）

---

## 17. 是否具备进入 Phase 1 的条件？

| 条件 | 状态 |
|---|---|
| 产品范围冻结 | 是（文档） |
| TOC/CCPM/Buffer/Lean/σ/PDCA-OODA 统一 | 是（文档） |
| Twin 含 Constraint Layer | 是（文档） |
| 深圳初中数学图谱+依赖+内容策略 | 是（文档） |
| OD-CONTENT 不再 OPEN | 是 |
| 人工批准本报告 | **否（等待）** |
| OD-REUSE / OD-STACK 批准 | **否** |
| 业务代码 | 禁止 |

**结论：理论与范围已具备审阅条件；不具备未经批准即进入 Phase 1 的条件。**

~~Phase 0 的 Task Package 列表须在批准后增补：Constraint Engine、CCPM/Buffer、Waste/Quality、`sz_junior_math` 内容包；删除“通用图谱”表述。本阶段不执行这些包。~~  
已由 Amendment 002 + [AILOS_TASK_PACKAGES.md](./AILOS_TASK_PACKAGES.md) 覆盖。

---

## PHASE 0.5 COMPLETE
