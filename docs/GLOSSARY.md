# 术语表

所有 Phase 0 文档必须使用本表中的术语。禁止同义混用。

| 术语 | 定义 | 禁止混用为 |
|---|---|---|
| **Redmancy** | 产品对外名称（学生/家长可见品牌） | 用开发代号对外称呼产品 |
| **AILOS** | 开发代号：AI Learning Operating System；仓库、包名、文档文件名沿用 | 对外品牌名 |
| **Student** | 学习主体聚合根，拥有目标、计划、证据与掌握状态 | User（User 仅指认证身份） |
| **Account** | 认证与授权身份，基础设施概念 | Student |
| **Student Digital Twin** | 学生对学习相关状态的可计算投影，分 Data/Evidence/State/Prediction/Decision 五层 | 用户画像、标签云 |
| **LearningGoal** | 学生要达成的可验证学习目标（含截止约束） | 课程、班级、打卡 |
| **LearningObjective** | 目标下可评估的子目标，绑定知识与能力 | 任务 |
| **KnowledgePoint** | 知识图谱中的节点 | 章节、目录树叶子 |
| **KnowledgeEdge** | 知识点关系：Prerequisite / Successor / Related / Contains / Transfer / Equivalent / Derived；另 `[仅架构占位]` CrossSubject（跨学科） | 父子树 |
| **Skill / Competency** | 独立于知识的能力维度（Bloom：Recall→Create） | 知识点 |
| **Mastery** | 由证据推导的连续掌握状态 \(0.0\sim1.0\)，含快照与趋势，不是完成率 | 完成、正确率、分数 |
| **Retrievability** | FSRS 输出的当前可提取概率 | Mastery |
| **Stability** | FSRS 记忆稳定性（天） | 掌握度 |
| **Evidence** | 从原始行为中提炼、带权重与效度的学习证据 | 原始日志、埋点 |
| **Raw Data / LearningEvent** | 真实发生的不可篡改事件 | Evidence |
| **LearningPlan** | 为实现目标生成的可适应计划 | 课表、待办清单 |
| **PlanItem** | 计划中的一条安排 | Task |
| **LearningTask** | 可执行学习工作单元 | 完成即掌握 |
| **LearningActivity** | 一次具体学习动作（答题、讲解、回忆） | Task |
| **StudySession** | 一段连续学习时间窗 | 日活 |
| **Question** | 可评估项目 | 卡片 |
| **QuestionAttempt** | 一次作答 | 掌握 |
| **Mistake** | 错误实例，必须进入诊断-变式-再评闭环 | 错题收藏 |
| **Assessment** | 有明确评价目的的评测 | 练习 |
| **Diagnosis** | 基于证据的知识/能力缺口解释 | LLM 随口判断 |
| **Next Action** | 系统对“下一步做什么”的决策输出 | 推荐 Feed |
| **Deterministic Engine** | 可复现、可审计、可测试的算法组件 | LLM 直接写库 |
| **AI Capability** | 解释、生成、理解、建议的能力，默认不写核心状态 | Agent 自治系统 |
| **Hybrid Decision** | AI 提议 + 确定性校验/落账 | 纯 AI 规划 |
| **Constraint / Drum** | 当前阻止目标的最大约束（TOC） | 缺口清单、薄弱点散文 |
| **Constraint Score** | Impact × Urgency × Risk × Goal Dependency | AI 主观优先级 |
| **Critical Learning Chain** | 通往目标的最紧未掌握依赖路径（CCPM） | 教材目录、Todo List |
| **Learning Buffer** | 集中安全时间：Review/Forgetting/Schedule/Exam | 每个任务加时 |
| **Buffer Consumption** | Planned Mastery − Actual Mastery | 任务延期天数 |
| **Waste** | 不服务 Drum/关键链/缓冲的学习行为 | 不够努力 |
| **Subject Plugin / Content Pack** | 可发布的学科内容包；领域允许多 Subject | 「领域只能有数学」 |
| **enabled_subjects / target_exam** | 学生产品配置 | 领域禁令 |
| **L3 / L4** | 课时 / 技能单元（Mastery 挂 L4） | 把课时当掌握 |
| **EmotionState** | 五维派生情绪 | LLM 心情分 |
| **School Context** | 校历/作业/考试约束（主系统） | 课表当掌握 |

## 核心不变量（口头契约）

1. 完成任务 ≠ 掌握知识。
2. LLM 不能成为不可审计的核心业务状态源。
3. 知识结构是图，不是树。
4. 知识 ≠ 能力。
5. 错题不是收藏夹。
6. 游戏化禁止签到 / 积分 / 徽章。
7. 先打破最大约束；禁止优化非约束。
8. 计划必须是关键链 + 缓冲，不是待办堆。
9. 领域支持五学科与初高中；Phase 1 **仅启用**深圳初中数学。
10. 学校是主系统；校内作业/考试优先于系统任务。
