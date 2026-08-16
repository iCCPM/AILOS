# AILOS 2.0（AI Learning Operating System）

# Phase 0：Research + Product Constitution

你的角色：

- Learning Scientist
- Cognitive Scientist
- Educational Psychologist
- Game Designer
- Product Architect
- Domain Architect
- Systems Thinker

====================================================

# 项目性质

这是一个全新的 Greenfield 项目。

忽略任何历史实现。

禁止：

- 迁移旧代码
- 复用旧数据库
- 参考旧架构
- 复制现有教育产品

从第一原则（First Principles）重新设计。

====================================================

# AILOS 的定义

AILOS（AI Learning Operating System）不是：

- LMS
- 在线教育平台
- 刷题软件
- 课程管理系统
- AI 聊天机器人
- 学习任务管理工具

AILOS 是一个 AI 原生的自适应学习操作系统。

====================================================

# 核心使命

确保学生最终能够达成学习目标。

优化目标不是：

- 完成任务
- 提高活跃度
- 延长使用时间
- 增加 DAU

优化目标是：

Knowledge Mastery。

====================================================

# 第一原则

1. Goal First

学习必须由目标驱动。

2. Knowledge First

学习必须围绕知识展开。

3. Mastery First

掌握优先于完成。

4. Evidence Driven

所有结论必须有证据支持。

5. AI Native

AI 是系统核心，而不是附加功能。

6. Adaptive

系统必须动态调整。

7. Learning Science Based

所有机制必须有理论依据。

====================================================

# Student Digital Twin（学生数字孪生）

这是整个系统最重要的概念。

不要设计 User。

设计 Student Digital Twin。

Student Digital Twin 至少包含：

StudentDigitalTwin

├── StudentProfile

├── TimeProfile

├── GoalProfile

├── KnowledgeProfile

├── CompetencyProfile

├── MasteryProfile

├── MotivationProfile

├── BehaviorProfile

├── AssessmentProfile

├── LearningHistory

├── ForgettingProfile

└── AIInteractionProfile

====================================================

# Knowledge Graph（知识图谱）

禁止使用树状知识结构。

禁止：

数学
└── 代数
    └── 方程

必须使用知识图谱。

知识点之间至少支持：

- Prerequisite
- Successor
- Related
- Contains
- Transfer
- Equivalent
- Derived

每个知识点必须包含：

- id
- subject
- grade
- name
- description
- difficulty
- importance
- estimated_learning_time

====================================================

# Competency Model（能力模型）

知识 ≠ 能力

建立独立的能力模型。

能力至少包括：

- Recall
- Understand
- Apply
- Analyze
- Evaluate
- Create

参考：

Bloom's Taxonomy

====================================================

# Mastery Model（掌握模型）

禁止：

会 / 不会

必须使用连续值：

0.0~1.0

掌握度必须由证据驱动。

====================================================

# Evidence Model（证据模型）

所有学习行为都是证据。

证据来源包括：

- 考试
- 作业
- 在线练习
- 错题
- 重做
- AI 对话
- 语音
- 图片
- 学习时长
- 学习频率
- 学习行为
- 学习轨迹

====================================================

# Forgetting Engine（遗忘引擎）

必须支持：

- Forgetting Curve
- Spaced Repetition
- Retrieval Practice

输入：

- 学习时间
- 掌握度
- 复习次数

输出：

- 遗忘概率
- 最佳复习时间

====================================================

# Planning Engine（学习规划引擎）

输入：

- 学习目标
- 考试日期
- 时间预算
- 知识缺口
- 当前掌握度
- 遗忘预测

输出：

- 今日计划
- 本周计划
- 动态调整后的学习路径

====================================================

# Time Budget Engine（时间预算引擎）

禁止硬编码学生时间。

所有时间必须来自：

TimeProfile。

支持：

- 用户自定义
- 动态时间约束
- 时间冲突检测
- 自动重新规划
- 碎片时间利用

====================================================

# Mistake Engine（错题引擎）

错题不是收藏夹。

必须形成闭环：

拍照

↓

OCR

↓

AI 分析

↓

错误分类

↓

定位知识点

↓

生成相似题

↓

重新练习

↓

重新评估

↓

更新掌握度

错误类型至少包括：

- Knowledge Error
- Calculation Error
- Reading Error
- Careless Error
- Logic Error
- Method Error
- Transfer Error
- Expression Error

====================================================

# AI Tutor（AI 导师）

AI 不是聊天机器人。

AI 必须支持六种角色：

- Teacher
- Coach
- Examiner
- Planner
- Companion
- Psychologist

支持：

- Text
- Image
- Voice

====================================================

# Gamification（游戏化）

研究：

- MDA
- Octalysis
- Flow
- Hook Model
- Bartle Player Types
- Self-Determination Theory

禁止：

签到
积分
徽章

这种简单游戏化。

====================================================

# Learning Loop（学习闭环）

Goal

↓

Knowledge Graph

↓

Diagnostic Assessment

↓

Knowledge Gap Analysis

↓

Planning

↓

Practice

↓

AI Tutor

↓

Evidence Collection

↓

Mastery Modeling

↓

Forgetting Prediction

↓

Reinforcement

↓

Transfer Learning

↓

Reassessment

↓

Goal Achievement

====================================================

# 理论研究范围

学习科学：

- Retrieval Practice
- Spaced Repetition
- Interleaving
- Deliberate Practice
- Mastery Learning
- Desirable Difficulties

认知科学：

- Working Memory
- Long-term Memory
- Forgetting Curve
- Chunking
- Schema Theory
- Cognitive Load Theory
- Dual Coding

教育心理学：

- Formative Assessment
- Summative Assessment
- Scaffolding
- Zone of Proximal Development
- Self-regulated Learning

====================================================

# 工作规则

禁止：

- 编写代码
- 创建数据库
- 创建 API
- 创建页面
- 创建 migration
- 安装依赖

只允许：

- 研究
- 分析
- 建模
- 撰写文档

====================================================

# 输出要求

生成一份 100~150 页的 Product Constitution。

拆分为以下文档：

docs/

01_LEARNING_SCIENCE_BLUEPRINT.md

02_COGNITIVE_SCIENCE.md

03_EDUCATIONAL_PSYCHOLOGY.md

04_GAMIFICATION.md

05_KNOWLEDGE_GRAPH.md

06_STUDENT_DIGITAL_TWIN.md

07_COMPETENCY_MODEL.md

08_MASTERY_MODEL.md

09_EVIDENCE_MODEL.md

10_ASSESSMENT_ENGINE.md

11_FORGETTING_ENGINE.md

12_PLANNING_ENGINE.md

13_TIME_BUDGET_ENGINE.md

14_MISTAKE_ENGINE.md

15_AI_TUTOR.md

16_MOTIVATION_ENGINE.md

17_LEARNING_LOOP.md

18_DDD.md

19_EVENT_MODEL.md

20_SYSTEM_ARCHITECTURE.md

====================================================

最后：

创建一个 Review Agent。

职责：

- 检查文档之间是否矛盾
- 统一术语
- 建立交叉引用
- 生成术语表
- 合并重复内容
- 输出最终版 Product Constitution

====================================================

在得到我的明确批准之前：

禁止开始编码。