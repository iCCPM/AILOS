# 限界上下文

**Status:** Phase 0 Canonical

Web / UI 属于 **Interface** 上下文，只能发 Command / Query，**禁止直接修改 Domain 内部状态**。

---

## 1. 上下文地图

```text
Identity (Account)
    ↓ 仅提供 student_id
Student
    ↓
Goal ←──────────── Knowledge (多 Subject；Phase 1 仅启用数学包)
    ↓                    ↑
Constraint ← Mastery/Time/Memory
    ↓
Planning (CCPM + Buffer) ← Time + School
    ↓                    │
Learning ───────────────► Assessment
    ↓                        ↓
Mistake ──────────────────► Evidence/Mastery
    ↓                        ↓
AI (只读 Twin + 写 Interaction / 提议)    Analytics (只读投影)
```

依赖方向：**只允许向“更稳定的定义”与“更内核的状态”流动。**  
禁止 Mastery 依赖 Web。禁止 Knowledge 依赖 AI 才能存在节点。

---

## 2. 各上下文

### Identity

- **归属：** Account、凭证
- **可改：** 登录、注销、会话
- **依赖：** 无学习内核
- **通信：** 发出 `StudentLinked` 后由 Student 创建聚合

### Student

- **归属：** Student、TimeProfile 声明、非掌握 Profile
- **可改：** 学生资料、时间声明
- **依赖：** Identity
- **通信：** 发布 Student 生命周期事件

### Goal

- **归属：** LearningGoal、Objective
- **可改：** 目标状态机
- **依赖：** Knowledge（绑定已发布节点）、Student
- **通信：** Goal 事件 → Planning

### Knowledge（含 Curriculum）

- **归属：** Subject、Domain、Point、Edge、Skill、Question 定义
- **可改：** 内容治理角色
- **依赖：** 无学生数据
- **通信：** 发布内容版本；其他上下文只读

### Constraint

- **归属：** ConstraintInstance、Drum
- **可改：** 仅 Constraint Engine
- **依赖：** Goal、Knowledge、Mastery、Time（只读）
- **通信：** 发布 `ConstraintRecalculated` → Planning / Decision

### Planning

- **归属：** CriticalLearningChain、LearningBuffer、LearningPlan、PlanItem
- **可改：** 仅 CCPM Planning Engine
- **依赖：** Constraint、Goal、Mastery 读模型、Time、Knowledge、**School**、Emotion（降载）
- **通信：** 订阅 ConstraintRecalculated、MasteryUpdated、TimeChanged、Goal*、School* ；发布 Plan*
- **禁止：** 无 Drum/无链出计划；OR-Tools 选知识点；系统任务压过校内考试/作业

### Learning

- **归属：** Task、Session、Activity、Attempt 过程
- **可改：** 任务状态机
- **依赖：** Planning（领取任务）、Knowledge 只读
- **通信：** 发布 Task*、Session*、Attempt 原始事件

### Assessment

- **归属：** Assessment 定义与评价提交
- **可改：** 评估状态机、客观分
- **依赖：** Knowledge
- **通信：** 发布 Assessment* → Evidence

### Mastery（含 Evidence）

- **归属：** Evidence committed、Mastery、Snapshot
- **可改：** 仅本上下文引擎
- **依赖：** 事件（Learning/Assessment/Mistake）+ Knowledge ID 校验
- **通信：** 发布 MasteryUpdated 给 Planning/Analytics/Goal 风险

### Mistake

- **归属：** Mistake、Pattern、OCR 工件引用
- **可改：** 错题生命周期
- **依赖：** Learning/Assessment 事件、AI 提议、Knowledge
- **通信：** 发布 Mistake* ；请求 Planning 插入复习任务

### AI

- **归属：** AIInteraction、草案、模型路由配置
- **可改：** 交互日志与草案
- **依赖：** 只读 Query 到 Twin/Knowledge
- **通信：** 草案以 Command 提交给 Assessment/Mistake/Knowledge 治理
- **禁止：** 订阅后直接改 Mastery

### School

- **归属：** Calendar、ExamSchedule、HomeworkQueue、TeachingProgress
- **可改：** 学生录入/拍照确认；学校同步 `[仅架构占位]`
- **依赖：** 无掌握写权
- **通信：** 发布 School* → Planning、Content
- **原则：** 学校主系统，AILOS 辅助。细则 [AILOS_SCHOOL_CONTEXT.md](./AILOS_SCHOOL_CONTEXT.md)

### Analytics

- **归属：** 读模型、趋势、Motivation 代理指标
- **可改：** 仅自己的投影（可重建）
- **依赖：** 全部事件只读
- **通信：** 无写回内核（Motivation 代理若影响 Decision，必须作为 Planning 输入的只读信号，规则公开）

### Interface（Web 等）

- **归属：** DTO、会话 UX
- **可改：** 无领域状态
- **通信：** HTTP/GraphQL Command Bus

---

## 3. 跨上下文通信

默认：**异步领域事件 + 幂等投影**。  
需要用户同步响应的（开始任务、提交答案）：**同步应用服务** 调用领域，然后发事件。

反腐层：

- AI JSON → 领域 Command
- OCR 结果 → Mistake 命令
- FSRS/BKT 库 → Mastery 适配器（版本钉扎）

---

## 4. 数据所有权一句话

谁能破坏不变量，谁拥有数据。其他人复制投影。
