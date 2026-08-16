# CONSTITUTION AMENDMENT 002 — Architecture Freeze v2

**生效：** Phase 0.6  
**效力：** 修订 Amendment 001 中把产品启用误写成领域禁令的条款。  
**不废除：** Learning Science、Constraint、CCPM、Learning Loop、Event Model、Deterministic/AI Boundary 等已冻结内核。  
**未批准前禁止进入编码。**

---

## A. 修正条款

### A1. 学科是领域能力，启用是产品配置

**废止 Amendment 001 条款 10 的领域读法**（“只允许深圳初中数学插件”作为领域不变量）。

**新条款：**

1. 领域模型必须能表达 Subject ∈ {Mathematics, Chinese, English, Physics, Chemistry}，学段 ∈ {junior_7_9, senior_10_12}。
2. 哪些学科对某学生启用，只存在于 `student_profile.enabled_subjects` 与 `student_profile.target_exam`。
3. Phase 1 **产品配置**：学生 A 启用 `sz_junior_math` + `shenzhen_zhongkao`；学生 B 为高考方向占位，`enabled_subjects=[]`，暂不启用。
4. 文档用语一律改为「Phase 1 仅启用」，禁止「领域仅允许 / 禁止扩展学科」。

**受影响：** DOMAIN_MODEL、KNOWLEDGE_GRAPH、BOUNDED_CONTEXTS、PRODUCT_MODEL、TWIN_V2、CONSTRAINT_DRIVEN_LOOP、GLOSSARY、TRACEABILITY、INDEX、PHASE0_5 报告中的禁令句、Amendment 001 条款 10（被本条覆盖）。

### A2. 知识粒度 L1–L4

L1/L2 仍为已发布权威层。正式定义 L3（课时）与 L4（技能单元）。  
Mastery 挂载在 **L4**（BKT KC / FSRS 卡片）；L2 为规划与展示的上卷。  
KnowledgePoint × Skill(Bloom) = **矩阵**，不是树。

**受影响：** DOMAIN_MODEL、KNOWLEDGE_GRAPH、DATA_EVIDENCE_STATE、DATABASE_SCHEMA、TRACEABILITY。

### A3. Twin 增加 Emotion Layer

新增 EmotionState（五维）。AI 只提议，确定性规则写入。Planning 在 frustration/anxiety 超阈时降载。  
Phase 1 最小实现；深度情感计算 [仅架构占位]。

**受影响：** TWIN_V2、AI_ARCHITECTURE、DETERMINISTIC_AI_BOUNDARY、EVENT_MODEL、DATABASE_SCHEMA。

### A4. School 是主系统，AILOS 是辅助系统

新增 School Bounded Context。Planning 必须同时消费 School Constraints + Student Constraints + Learning Goals。校内作业与校内考试优先于系统任务。课表**不是**掌握来源。

**受影响：** BOUNDED_CONTEXTS、DOMAIN_MODEL、CCPM、EVENT_MODEL、新文档 SCHOOL_CONTEXT。

### A5. 错题引擎独立成文

DOMAIN_MODEL §2.11 / §3 保留实体与强制闭环；细节迁入 `AILOS_MISTAKE_ENGINE.md`，禁止两处重复定义生命周期规则。

**受影响：** DOMAIN_MODEL、新文档 MISTAKE_ENGINE。

### A6. 内容策略升级为 Content Engine

`SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md` 降为历史附录（SUPERSEDED）。  
四层来源 + 统一入库流水线。家庭自用允许采集公开题；删除「禁止爬取」领域禁令，改为工程自律。

**受影响：** CONTENT_STRATEGY（标记取代）、新文档 CONTENT_ENGINE、QUALITY（准入对接）。

### A7. AI 能力域显式化

在六角色之上补充 Diagnosing / Reviewing / Generating / Curating / OCR Analysis。

**受影响：** AI_ARCHITECTURE。

### A8. 逻辑库表与任务包修订

新增 DATABASE_SCHEMA。修订 TP-01–20 并新增 TP-21–25。现行 TP 细节以 `AILOS_TASK_PACKAGES.md` 为准。

**受影响：** PHASE0_COMPLETION_REPORT §6（SUPERSEDED 细节）、新 TASK_PACKAGES、TRACEABILITY。

---

## B. 范围护栏（写入每条新能力）

每个新增能力必须带且只带其一：

- `[P1 构建]`
- `[仅架构占位]`

Phase 1 最小启用：1 名学生（中考方向）、sz_junior_math、情绪最小版、学校最小版（日历 + 考试日程 + 作业拍照入口）。

---

## C. 不改动的冻结内核

- Constraint-Driven Learning Loop 步骤
- TOC / CCPM / Buffer / Lean / Six Sigma / PDCA×OODA
- Data → Evidence → State → Prediction → Decision
- LLM 不得成为核心状态源
- 完成 ≠ 掌握；禁止积分徽章签到
