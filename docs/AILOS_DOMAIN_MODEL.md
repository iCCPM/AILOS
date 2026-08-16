# 领域模型

**Status:** Phase 0 Canonical + Phase 0.5/0.6 补丁  
从业务关系出发，不为“每张表一个实体”而建模。  
Phase 0.5：ConstraintInstance、CriticalLearningChain、LearningBuffer。  
Phase 0.6：多学科 Subject、L1–L4、KP×Skill **矩阵**、School、EmotionState。学科启用是产品配置，不是领域禁令。Phase 1 **仅启用** `sz_junior_math`。

约定：

- **Owner** = 拥有写入不变量的 Bounded Context
- **修改** = 能改变聚合内部状态
- **读取** = 可复制只读投影

---

## 1. 聚合与实体总览

```text
Account (Identity, 非学习内核)

Student
  ├── StudentDigitalTwin（投影，非第二聚合根）
  ├── LearningGoal ── LearningObjective
  ├── ConstraintInstance（Drum）
  ├── CriticalLearningChain
  ├── LearningBuffer（Review/Forgetting/Schedule/Exam）
  ├── LearningPlan ── PlanItem ── LearningTask
  ├── StudySession ── LearningActivity
  ├── QuestionAttempt / AssessmentAttempt
  ├── Mistake
  ├── Evidence
  ├── Mastery ── MasterySnapshot
  ├── EmotionState
  └── AIInteraction

Curriculum/Knowledge（内容治理，跨学生共享）
  Subject ── KnowledgeDomain(L1) ── KnowledgePoint(L2–L4)
  Skill
  KnowledgePointSkill（矩阵）
  KnowledgeEdge
  Question / ContentItem

School（主系统约束，非掌握来源）
  SchoolCalendar / Semester / ClassSchedule
  TeachingProgress / HomeworkQueue / ExamSchedule
```

知识内容不是学生拥有的；学生拥有的是对节点的 Mastery 与 Attempt。

---

## 2. 实体规格

### 2.1 Student

| 项 | 内容 |
|---|---|
| 职责 | 学习主体；Twin 的锚点 |
| Owner | Student |
| 生命周期 | 注册 → Active → Archived |
| 核心字段 | student_id, account_id, enabled_subjects[], target_exam, stage, content_packs_enabled[] |
| 关系 | 1—N Goal, Plan, Evidence, Mastery |
| 修改 | 学生改资料；系统改派生状态 |
| 只读 | 分析、家长（若启用） |

### 2.2 LearningGoal

| 项 | 内容 |
|---|---|
| 职责 | 可验证的学习目的与约束 |
| Owner | Goal |
| 生命周期 | 见状态机 Draft→…→Achieved/Abandoned |
| 核心字段 | title, success_criteria, deadline?, domain_ids, time_policy_ref, target_school, reference_cutoff, subject_target_profiles |
| 关系 | 含 Objectives；驱动 Plan；`subject_target_profiles` 定义每科目标 L2 板块集合与每板块目标 Bloom 层级（目标画像，见 PRODUCT_MODEL） |
| 修改 | 学生命令 + 系统风险标记 |
| 只读 | AI 解释器 |

`subject_target_profiles` 结构（逻辑）：

```text
subject_target_profiles[]:
  subject                  # Mathematics / …
  topic_targets[]:
    l2_id                  # 目标 L2 板块
    target_bloom_level     # 该板块达标所需 Bloom（非绝对最高层）
    target_l4_ids[]        # 该板块纳入目标的 L4 技能单元
```

`target_school` / `reference_cutoff`：学校目标与参考分数线；**学生视图不展示分数缺口**，差距细节仅家长视图（Phase 1 家长视图不建）。

### 2.3 LearningObjective

| 项 | 内容 |
|---|---|
| 职责 | 目标的可评估切片 |
| Owner | Goal |
| 生命周期 | 随 Goal |
| 核心字段 | knowledge_point_ids, competency_targets, mastery_threshold |
| 关系 | 多对多知识点 |

### 2.4 Subject / KnowledgeDomain / KnowledgePoint

| 项 | 内容 |
|---|---|
| 职责 | 知识图谱。**禁止树作为唯一结构**。Subject 枚举见下，学段 junior/senior 均可建模 |
| Owner | Knowledge |
| 生命周期 | Draft → Published → Deprecated |
| 核心字段 | id, subject, stage, level(1–4), grade, name, description, difficulty, importance, estimated_learning_time, content_pack? |
| 关系 | Contains 分层；Prerequisite 等见边；**不是**只能有一棵教材树 |
| 修改 | 内容治理；AI 仅草案 |
| 只读 | 全学习内核 |

**Subject（领域，始终可存）：** Mathematics, Chinese, English, Physics, Chemistry。  
**stage：** junior_7_9, senior_10_12。  
**启用：** 只看 Student.enabled_subjects / content_packs。Phase 1 配置仅启用 Mathematics + sz_junior_math。

**粒度：** L1 Domain / L2 Topic / L3 Lesson / L4 Skill unit。规范与 ALG-QUAD 范例见知识图谱。  
**Mastery 挂载 L4**（论证见该文档）；L2 为上卷；L3 对齐学校课时。P1 无 L4 时允许 `l2_fallback`。

### 2.4b KnowledgePoint × Skill = 矩阵（不是树）

Skill（Bloom 及学科能力）是独立维度。一张关联表 `KnowledgePointSkill`：同一 L4 可测多个 bloom_level；同一 Skill 可挂多个知识点。  
禁止把 Bloom 做成 KnowledgePoint 的子节点树（那会复制节点、破坏图复用）。

题目必须同时绑 `knowledge_point_ids`（优先 L4）与 `skill_ids` / `competency`。

### 2.5 KnowledgeEdge

类型（Constitution 全覆盖）：Prerequisite, Successor, Related, Contains, Transfer, Equivalent, Derived。  
Successor 可作为 Prerequisite 的反向投影，但存储可只存一种方向 + 推导。OPEN `OD-EDGE-CANONICAL`。

**CrossSubject（跨学科依赖）`[仅架构占位]`：** 连接不同 Subject 的知识点，表示跨科前置/支撑。  
首个范例（不实现内容）：物理·滑动变阻器电压分析 ←依赖→ 数学·分式恒等变形（`ALG-FRAC` 相关 L4）。  
Phase 1 **不建**跨学科内容包与派发。

### 2.6 Skill

| 项 | 内容 |
|---|---|
| 职责 | 能力（Bloom 及学科技能），**≠ 知识点** |
| Owner | Knowledge（定义） / Mastery（状态） |
| 核心字段 | skill_id, bloom_level, description, subject? |
| 关系 | **矩阵** KnowledgePointSkill；Question/Evidence 带 competency |

### 2.6b ConstraintInstance / CriticalLearningChain / LearningBuffer

| 项 | 内容 |
|---|---|
| 职责 | TOC Drum、CCPM 关键链、四类缓冲 |
| Owner | Constraint / Planning |
| 生命周期 | 每次重算出快照；链随 Goal/掌握变化 |
| 核心字段 | 见 Constraint / CCPM / Buffer 文档 |
| 修改 | 仅对应引擎 |
| 只读 | Web、AI |

### 2.7 LearningPlan / PlanItem

| 项 | 内容 |
|---|---|
| 职责 | 关键链 + 缓冲装入时间窗后的可执行计划，**不是 Todo List** |
| Owner | Planning |
| 生命周期 | 版本化；Adapted 产生新版本，旧版只读 |
| 核心字段 | goal_id, twin_version, drum_id, critical_chain[], buffers, solver_version |
| 修改 | 仅 CCPM Planning Engine（OR-Tools 只排程） |
| 只读 | Web、AI Planner 角色 |

### 2.8 LearningTask

| 项 | 内容 |
|---|---|
| 职责 | 可执行单元（Recall/New/Transfer/Reassessment/MistakeReview） |
| Owner | Learning |
| 生命周期 | 见状态机 |
| 核心字段 | type, knowledge_point_ids, estimated_minutes, plan_item_id |
| 规则 | Completed 不写 Mastery |

### 2.9 LearningActivity / StudySession

| 项 | 内容 |
|---|---|
| 职责 | 过程记录；Session 是时间盒 |
| Owner | Learning |
| 核心字段 | started_at, ended_at, load_signals, activity_type |
| 修改 | 系统根据事件 |

### 2.10 Question / QuestionAttempt

| 项 | 内容 |
|---|---|
| 职责 | 评估项目与一次作答 |
| Owner | Assessment（定义）/ Learning（作答过程） |
| 核心字段 | 绑定 knowledge_points[], skills[], competency, solution_schema, source (bank/ai) |
| Attempt | 提示层级、用时、对错、评分状态 |
| 修改 | 作答中学生；评分 Hybrid |

### 2.11 Mistake / MistakePattern

| 项 | 内容 |
|---|---|
| 职责 | 错误实例与跨题模式；**必须闭环** |
| Owner | Mistake |
| 生命周期 | Detected → OcrDone → Classified → VariantScheduled → Reassessed → Resolved / Recurring |
| 核心字段 | image_ref?, ocr_text, error_type, kp_ids, source_attempt_id |
| 错误类型 | 8 类枚举权威定义见 [AILOS_MISTAKE_ENGINE.md](./AILOS_MISTAKE_ENGINE.md) §2 |
| 修改 | 引擎 + 学生确认分类；AI 只提议 |
| 闭环 | 强制关系见 §3；分类/变式/复测/Resolved **不在此重复定义** |

### 2.12 Assessment / AssessmentAttempt

| 项 | 内容 |
|---|---|
| 职责 | 有目的的评测（诊断/形成/总结/再评） |
| Owner | Assessment |
| 生命周期 | 见状态机 |
| 核心字段 | purpose, allowed_scaffold, item_set |

### 2.13 Evidence

见 Data/Evidence/State。Owner：Mastery 上下文中的 Evidence 服务。

### 2.14 Mastery / MasterySnapshot

Owner：Mastery。Snapshot 不可变。Trend 为读模型。

### 2.15 LearningEvent

Owner：各上下文产生，**统一事件日志**（逻辑上）。不可变。

### 2.16 AIInteraction

| 项 | 内容 |
|---|---|
| 职责 | 一次 AI 交互的审计单元 |
| Owner | AI |
| 核心字段 | role, model, hashes, task_id?, safety_flags |
| 修改 | 只追加 |

### 2.17 EmotionState

| 项 | 内容 |
|---|---|
| 职责 | Twin Emotion Layer 五维派生状态 |
| Owner | Student / Cognitive 规则服务 |
| 核心字段 | confidence, frustration, anxiety, boredom, engagement |
| 修改 | 仅确定性规则；AI 提案经 commit |
| 细则 | [AILOS_STUDENT_DIGITAL_TWIN_V2.md](./AILOS_STUDENT_DIGITAL_TWIN_V2.md) |

---

## 3. 错题引擎业务关系（强制）

```text
QuestionAttempt (failed) or PhotoIntake
    → Mistake
    → OCR (PaddleOCR, 复用)
    → AI 分析提议
    → error_type + knowledge_point（校验）
    → Generate/Select 相似题（优先题库，AI 补缺）
    → LearningTask(MistakeReview)
    → Reassessment
    → Evidence
    → Mastery
```

没有最后两步的“错题本”产品不合格。  
深化（分类学、根因协议、变式、FSRS 复测、Recurring）：[AILOS_MISTAKE_ENGINE.md](./AILOS_MISTAKE_ENGINE.md)。

---

## 4. 时间预算

`TimeProfile` 属于 Student 聚合的值对象集合：

- 周期规则（周历）
- 例外（考试日、请假）
- 碎片槽
- 历史遵守

Planning 读取，不手写学生作息。禁止硬编码“每天 2 小时”。

排程：**OR-Tools CP-SAT** 处理冲突与容量。  
必须同时吃 **School Constraints**（课表占用、作业截止、校内考试）+ Student Constraints + Goal。学校优先，见 [AILOS_SCHOOL_CONTEXT.md](./AILOS_SCHOOL_CONTEXT.md)。

---

## 5. 不建模为内核的东西

- User 积分、徽章、签到
- 把班级课表或 TeachingProgress **当作掌握来源**（课表只是约束）
- 章节树代替图谱
- 把「未启用学科」写成领域层不可建模
