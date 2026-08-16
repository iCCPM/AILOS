# PHASE 0 COMPLETION REPORT

**状态：PHASE 0 已被 Phase 0.5 部分取代**  
**现行完成标准见 [PHASE0_5_RECONCILIATION_REPORT.md](./PHASE0_5_RECONCILIATION_REPORT.md)。**  
**禁止：进入 Phase 1、写业务代码、改数据库、自动执行 Task Package。**

---

## 1. 做了什么

### 1.1 仓库审查

Greenfield。除 `README.md`（原仅 `# AILOS`）与 `prompts/PHASE0_PRODUCT_CONSTITUTION.md` 外无业务资产。无 apps、packages、schema、API、UI、测试。

### 1.2 竞品与复用

已检索 GitHub / 经典产品，结论：**复用引擎，不复用产品**。优先复用 FSRS、pyBKT、PaddleOCR、OR-Tools、NetworkX；吸收 OATutor 的掌握门与脚手架，不 Fork 其应用。详见产品模型与决策文档。

### 1.3 创建/修改的文档

| 路径 | 动作 |
|---|---|
| `docs/INDEX.md` | 新建（SoT 地图 + Constitution 映射） |
| `docs/GLOSSARY.md` | 新建 |
| `docs/TRACEABILITY.md` | 新建 |
| `docs/AILOS_PRODUCT_MODEL.md` | 新建 |
| `docs/AILOS_LEARNING_LOOP.md` | 新建 |
| `docs/AILOS_STUDENT_DIGITAL_TWIN.md` | 新建 |
| `docs/AILOS_LEARNING_SCIENCE_BLUEPRINT.md` | 新建 |
| `docs/AILOS_AI_ARCHITECTURE.md` | 新建 |
| `docs/AILOS_DOMAIN_MODEL.md` | 新建 |
| `docs/AILOS_BOUNDED_CONTEXTS.md` | 新建 |
| `docs/AILOS_EVENT_MODEL.md` | 新建 |
| `docs/AILOS_STATE_MACHINES.md` | 新建 |
| `docs/AILOS_DATA_EVIDENCE_STATE_MODEL.md` | 新建 |
| `docs/AILOS_DETERMINISTIC_AI_BOUNDARY.md` | 新建 |
| `docs/AILOS_PHASE0_DECISIONS.md` | 新建 |
| `docs/PHASE0_COMPLETION_REPORT.md` | 本文件 |
| `prompts/PHASE0_REVIEW_AGENT.md` | 新建（Constitution 要求的 Review Agent） |
| `README.md` | 更新为指向蓝图 |
| `docs/01_`–`20_` | **有意不创建**（避免双重 SoT，见 C-DOC-SET） |

---

## 2. 架构冲突

实现层无旧架构。文档/原则冲突：

1. **C-DOC-SET** — Constitution 20 文件 vs 本阶段 13 文件。
2. **C-FIRST-PRINCIPLES-VS-REUSE** — 禁止抄产品 vs 必须复用开源引擎。
3. **C-USER-VS-TWIN** — 不要 User vs 需要 Account。
4. **C-PAUSE-VS-FORGETTING** — 目标暂停 vs 间隔重复。

全文见 `AILOS_PHASE0_DECISIONS.md`。

---

## 3. 被废弃的旧设计

无仓库内旧实现。产品级废弃清单：完成率掌握、知识树、二分会不会、错题收藏、积分徽章签到、LLM 写掌握、Web 写领域、自研 OCR/SRS/求解器。

---

## 4. OPEN DECISION（摘要）

阻断 Phase 1 编码的：

- **OD-REUSE** 复用引擎政策
- **OD-PERSONA** 主用户
- **OD-STACK** Python API + TS Web 提案
- **OD-CONTENT** 第一份知识图谱与题库来源

不阻断但需尽快批：掌握混合公式、FSRS 粒度、Paused 时复习、家长/教师、语音、边存储、证据权重。

---

## 5. Phase 1–N 划分

```text
Phase
  → Milestone
    → Workstream
      → Task Package
        → Atomic Task
```

| Phase | 名称 | 目标 | 退出标准 |
|---|---|---|---|
| **0** | Constitution → Blueprint | 本阶段 | 本文档被人工接受 |
| **1** | Kernel Foundation | 身份、事件、图谱、Student、命令边界 | 可重放空事件日志；Web 无法直写掌握 |
| **2** | Evidence & Mastery | Evidence、BKT、FSRS、快照 | TaskCompleted ≠ Mastery 的自动化测试绿 |
| **3** | Goal & Planning | 目标、时间预算、OR-Tools、Next Action | 有遗忘队列时计划含 Recall |
| **4** | Learn & Assess | 任务会话、题库作答、评估状态机 | 形成性/总结性权重不同 |
| **5** | Mistake & AI Tutor | OCR 闭环、六角色中的 Teacher/Examiner | 错题未再评不能 Resolved |
| **6** | Adapt & Twin UX | 诊断、改编、Twin 可视化、非积分动机 | 学生能看到 Data/Evidence/State 分离 |
| **N** | 以后 | 语音、家长、教师、参数个性化训练、迁移实验 | 另立章程 |

Workstream 横切：Domain/Engines、AI Adapter、Interface、Observability/Audit、Content。

---

## 6. 约 20 个 Task Packages

**Status:** SUPERSEDED（细节）— 现行修订本见 [AILOS_TASK_PACKAGES.md](./AILOS_TASK_PACKAGES.md)（TP-01–20 修订 + TP-21–25）。  
以下正文保留 Phase 0 原文备查，**不得当开工清单**。

每个包含 Objective、Business Rules、Dependencies、Affected Modules、Acceptance Criteria、Tests、Traceability。Atomic Task 在 Phase 1 开工时再拆，本阶段只拆包。

---

### TP-01 单体仓库与工程骨架

- **Objective：** 建立 `apps/api` `apps/web` `packages/domain` 边界，CI 跑 lint/test 空套件。
- **Business Rules：** 无业务规则；禁止此时引入积分模块。
- **Dependencies：** OD-STACK 批准。
- **Affected：** repo 结构、CI。
- **Acceptance：** 目录符合边界；README 仍指向 docs。
- **Tests：** CI 绿灯。
- **Trace：** T-W1。

### TP-02 Identity 与 Student 聚合

- **Objective：** Account ≠ Student；创建 Student 不创建掌握。
- **Rules：** 无 Twin 内核字段可被注册接口写入。
- **Dep：** TP-01。
- **Modules：** Identity, Student。
- **AC：** 注册产生 Student；无 mastery 行或全空快照。
- **Tests：** 集成测试隔离。
- **Trace：** C-USER-VS-TWIN, T-P1。

### TP-03 事件日志与重放框架

- **Objective：** 统一事件信封、追加存储、重放 API（内部）。
- **Rules：** 事件不可变。
- **Dep：** TP-01。
- **Modules：** 平台、各上下文生产者。
- **AC：** 重放两次状态一致（空领域）。
- **Tests：** 幂等、顺序。
- **Trace：** T-D1, T-P4。

### TP-04 知识图谱（节点+7 类边）

- **Objective：** 发布一小域图；禁止仅树 API。
- **Rules：** Constitution 节点字段齐全；7 边类型。
- **Dep：** TP-01, OD-CONTENT。
- **Modules：** Knowledge。
- **AC：** 前置闭包查询正确；树形唯一结构的 API 不存在。
- **Tests：** 图夹具。
- **Trace：** T-G1, T-P2, R-KG-02。

### TP-05 能力模型（Bloom）

- **Objective：** Skill/Competency 与 KnowledgePoint 分离。
- **Rules：** 题目必须声明测哪一层。
- **Dep：** TP-04。
- **Modules：** Knowledge, Assessment 定义。
- **AC：** 同一知识点 Recall≠Apply 可独立。
- **Tests：** 模型约束。
- **Trace：** T-C1。

### TP-06 Command/Query 接口边界

- **Objective：** Web 只能走命令；无直接 Domain ORM 暴露。
- **Rules：** T-W1。
- **Dep：** TP-01–03。
- **Modules：** Interface, Application。
- **AC：** 架构测试失败当 UI 依赖 packages/domain 内部包。
- **Tests：** import 边界。
- **Trace：** T-W1。

### TP-07 Evidence 管道

- **Objective：** Proposed/Committed；权重表版本化。
- **Rules：** TimeOnTask 权重 0；无 commit 不碰 Mastery。
- **Dep：** TP-03。
- **Modules：** Mastery/Evidence。
- **AC：** 非法绑定知识点的证据拒绝。
- **Tests：** 权重表快照。
- **Trace：** T-P4, T-EVD。

### TP-08 FSRS 遗忘引擎

- **Objective：** **接入官方 FSRS 库**，不自写公式。
- **Rules：** 输出 D/S/R 与 due。
- **Dep：** TP-07, OD-FSRS-GRAIN。
- **Modules：** Forgetting adapter。
- **AC：** 官方样例向量一致。
- **Tests：** 黄金向量。
- **Trace：** T-F1, T-P7。

### TP-09 BKT 掌握引擎与 Snapshot

- **Objective：** **接入 pyBKT 或标准 4 参数 BKT**；快照不可变。
- **Rules：** 连续值；禁止正确率赋值。
- **Dep：** TP-07。
- **Modules：** Mastery。
- **AC：** 重放黄金作答序列；TaskCompleted 无证据不变。
- **Tests：** T-P3, T-M1, T-D1。
- **Trace：** 同上。

### TP-10 Mastery 混合读模型

- **Objective：** 实现版本化 blend（可先用提案公式）。
- **Rules：** 证据不足显示不足，不假装精确。
- **Dep：** TP-08, TP-09, OD-MASTERY-BLEND。
- **Modules：** Mastery 读侧。
- **AC：** 公式版本写入快照元数据。
- **Tests：** 固定输入输出。
- **Trace：** T-M1。

### TP-11 Goal 与 Objective 状态机

- **Objective：** Draft→Active→…；Achieved 绑定证据标准。
- **Rules：** 全 Completeness 任务不能 Achieved。
- **Dep：** TP-04, TP-09。
- **Modules：** Goal。
- **AC：** 反向验收：任务全完成+掌握不足 → 不能 Achieved。
- **Tests：** 状态机表。
- **Trace：** T-P1, T-P3。

### TP-12 TimeProfile 与 OR-Tools 预算

- **Objective：** **复用 OR-Tools**；无硬编码每日时长。
- **Rules：** 冲突计划失败。
- **Dep：** TP-02。
- **Modules：** Student Time, Planning。
- **AC：** 重叠槽被检测；改 TimeProfile 发事件。
- **Tests：** 求解夹具。
- **Trace：** T-T1。

### TP-13 Planning Engine 与 Recall 优先

- **Objective：** 生成今日/本周计划；遗忘队列非空必须含 Recall。
- **Rules：** T-P6, T-P7。
- **Dep：** TP-08, TP-11, TP-12, TP-04。
- **Modules：** Planning。
- **AC：** 给定到期卡片，计划非法若全是 New。
- **Tests：** 属性测试。
- **Trace：** T-P6, T-P7。

### TP-14 LearningTask / Session 状态机

- **Objective：** Planned…Expired；Completed 只发事件。
- **Rules：** 完成≠掌握。
- **Dep：** TP-13, TP-03。
- **Modules：** Learning。
- **AC：** Completed 处理器不调用 mastery.write。
- **Tests：** 契约测试。
- **Trace：** T-P3。

### TP-15 QuestionAttempt 与 Assessment 状态机

- **Objective：** 客观题确定性判分；purpose 影响权重。
- **Rules：** 总结性默认无脚手架。
- **Dep：** TP-05, TP-07。
- **Modules：** Assessment, Learning。
- **AC：** 有提示的正确 → ScaffoldedCorrect。
- **Tests：** 评分矩阵。
- **Trace：** 形成性/总结性科学蓝图。

### TP-16 诊断与前置闭包缺口

- **Objective：** Gap = 图算法 + Mastery 阈值，AI 只解释。
- **Rules：** AI 不能添加未计算节点为正式缺口。
- **Dep：** TP-04, TP-10。
- **Modules：** Diagnosis, AI 解释。
- **AC：** 夹具图缺口集合稳定。
- **Tests：** 图+掌握向量。
- **Trace：** T-P2, Hybrid 边界。

### TP-17 Mistake 闭环（PaddleOCR）

- **Objective：** **复用 PaddleOCR**；分类→变式→再评→Evidence。
- **Rules：** 未再评不能 Resolved；8 类错误枚举。
- **Dep：** TP-15, TP-04。
- **Modules：** Mistake, AI proposal。
- **AC：** 仅保存图片≠ Resolved。
- **Tests：** 状态机 + 假 OCR。
- **Trace：** T-X1。

### TP-18 AI Orchestrator 与校验器

- **Objective：** 角色声明、schema 校验、坏输出拒绝、审计哈希。
- **Rules：** 无 commit 路径改 Mastery。
- **Dep：** TP-06, TP-07。
- **Modules：** AI。
- **AC：** 虚构 knowledge_point_id 被拒。
- **Tests：** 契约/安全。
- **Trace：** T-P5, T-D1。

### TP-19 Teacher + Examiner MVP 体验

- **Objective：** 文本+图片教学与出题草案；出题优先题库。
- **Rules：** 讲解事件权重不导致掌握。
- **Dep：** TP-18, TP-15, TP-14。
- **Modules：** AI, Learning, Interface。
- **AC：** 学生完成讲解任务后掌握不变，除非另有评估证据。
- **Tests：** E2E 薄。
- **Trace：** T-P5, T-P3。

### TP-20 Twin 投影、Next Action 与非积分动机 UX

- **Objective：** UI 展示五层（至少 State vs Evidence 可区分）；Next Action 单一；无积分徽章签到。
- **Rules：** T-GM1；主指标掌握与目标风险。
- **Dep：** TP-10, TP-13, TP-16。
- **Modules：** Analytics 读模型, Web。
- **AC：** schema 与 UI 无 points/badge/checkin；有到期 Recall 时首页不是“继续新课”。
- **Tests：** R-GAM-01；E2E Next Action。
- **Trace：** T-GM1, T-P3, T-P7。

---

包数量：20。后续语音/家长/FSRS 个性化训练不在此 20 包内。

---

## 7. 是否具备进入 Phase 1 的条件？

**产品/科学/孪生/AI 边界/领域蓝图：是（文档完成）。**  
**开始编码：否，直到人工审阅并至少批准 OD-REUSE、OD-PERSONA、OD-STACK、OD-CONTENT。**

未批准前保持停止。

---

## 8. Review Agent 自检（本轮）

- 术语：统一 Student / Account / Mastery / Evidence / Retrievability。
- 闭环在产品模型与 Learning Loop 一致。
- Constitution 01–20 主题已映射，无第二套 01–20 文件。
- 发现的指令冲突已公开，未隐藏。

---

## PHASE 0 COMPLETE
