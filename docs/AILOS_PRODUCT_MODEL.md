# AILOS 产品模型

**Status:** Phase 0 Canonical + Phase 0.6.2 / 试用反馈显示原则  
**Constitution:** `prompts/PHASE0_PRODUCT_CONSTITUTION.md`  
**Trace:** Goal First · Knowledge First · Mastery First · Evidence Driven · AI Native · Adaptive · Learning Science Based  
**品牌：** 对外 Redmancy；开发代号 AILOS（见 GLOSSARY）

---

## 1. AILOS 究竟是什么？

AILOS（AI Learning Operating System）是一个 **AI 原生的自适应学习操作系统**。

它的工作不是“管理课程”或“陪学生聊天”，而是：

> 持续把学生的真实学习行为变成证据，把证据变成可审计的掌握状态，再据此规划下一步行动，直到学习目标被证据证明达成。

用操作系统类比：

| OS 概念 | AILOS 对应 |
|---|---|
| 进程 | LearningTask / StudySession |
| 调度器 | Planning Engine + Time Budget Engine |
| 文件系统 | Knowledge Graph |
| 内核状态 | Mastery / Twin State |
| 系统调用 | LearningEvent |
| 驱动 | AI Tutor 多角色（解释/出题/陪伴，不写内核） |
| 内存管理 | Cognitive Load / TimeProfile |
| 垃圾回收 | Forgetting Engine（过期掌握的再激活） |

优化目标只有一个：**Knowledge Mastery → Goal Achievement**。  
不是完成任务、不是 DAU、不是使用时长、不是活跃度。

---

## 2. AILOS 不是什么（产品边界）

| 明确排除 | 原因 |
|---|---|
| LMS / 课程管理系统 | 优化“交付内容与完成进度”，不优化掌握 |
| 在线教育平台 / 网课 | 视频观看 ≠ 掌握 |
| 刷题软件 | 题量与正确率会替代证据 |
| AI 聊天机器人 | 对话没有强制进入 Evidence → Mastery |
| 学习任务管理工具 | 待办完成会伪装成学习成功 |
| 错题收藏夹 | 收藏不是闭环 |
| 简单游戏化（签到/积分/徽章） | Constitution 明确禁止；会劫持优化目标 |

允许存在的“看起来像功能”的模块（练习、对话、计划、错题），都必须作为 **Learning Control Loop 的一段**，而不是独立产品。

---

## 3. 用户与角色

Constitution 要求：**不要设计 User，设计 Student Digital Twin。**

落地解释（避免无法登录的系统）：

| 角色 | 是否产品一等公民 | 职责 |
|---|---|---|
| **Student** | 是 | 唯一学习主体；拥有 Goal、Twin、Mastery |
| **Account** | 基础设施 | 登录、鉴权、设备；**不得**进入掌握计算 |
| Parent | OPEN DECISION | 若做，只读 Twin 与目标风险，不可改 Mastery |
| Teacher / Coach | OPEN DECISION | MVP 默认不做班级教学 |
| Content Author | 系统内部 | 知识图谱与题目的治理，不面向学生 |
| AILOS System | 系统演员 | 调度、评测、状态更新 |
| Human Reviewer | 治理 | 审计 AI 建议与错题标注争议 |

**范围已冻结（Amendment 001）：** 深圳初中生 · 数学 · 北师大版 · 深圳中考。  
见 `prompts/CONSTITUTION_AMENDMENT_001.md`。OD-PERSONA 的范围部分已关闭。

---

## 4. 核心价值主张

对学生：

1. 我知道自己离目标还差什么（缺口，而不是“还有多少任务”）。
2. 我每次打开系统，下一步是被证据决定的，而不是被目录决定的。
3. 我曾经会的不会被遗忘引擎默默丢掉。
4. 我的错题会被诊断、变式、再评估，而不是堆在收藏夹。
5. AI 能教、能问、能陪，但不能“嘴上说我会了”。

对系统：

- 任何掌握结论必须能回答：哪条 Evidence、哪个算法、哪个快照。

---

## 5. 核心业务闭环（产品层）

```text
Goal → Constraint Identification → Critical Learning Chain
  → Planning(+Buffer) → Learning → Assessment → Evidence
  → Mastery Update → Constraint Recalculation
  → Adaptive Replanning → Next Learning Action
```

详细规格见 [AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md](./AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md)。  
旧环见历史附录 [AILOS_LEARNING_LOOP.md](./AILOS_LEARNING_LOOP.md)。

**产品铁律：** 任务 Completed 只产生 `TaskCompleted` 事件，**绝不**直接把 Mastery 设为已掌握。

---

## 6. 竞品研究（GitHub + 商业）

检索范围：自适应学习、ITS、知识追踪、间隔重复、知识图谱学伴、错题闭环、FSRS/BKT。

### 6.1 高质量开源对照

| 项目 | 定位 | 精华 | AILOS 态度 |
|---|---|---|---|
| [open-spaced-repetition/ts-fsrs](https://github.com/open-spaced-repetition/ts-fsrs) / [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) MIT | 间隔重复调度算法 | DSR 模型：Difficulty / Stability / Retrievability；可训练参数 | **必须复用**，禁止自研 SM-2/FSRS |
| [CAHLR/pyBKT](https://github.com/CAHLR/pyBKT) MIT | BKT 掌握估计 | Cognitive Tutor 同族 4 参数 BKT 及变体 | **必须复用或薄封装**，禁止用正确率冒充 Mastery |
| [CAHLR/OATutor](https://github.com/CAHLR/OATutor) MIT | 开源 ITS | 掌握门槛解锁、脚手架提示、按最弱技能选题 | **吸收机制，不 Fork 产品**（Firebase/GitHub Pages/代数教材不是 AILOS） |
| [pykt-team/pykt-toolkit](https://github.com/pykt-team/pykt-toolkit) | 深度知识追踪评测 | DKT/AKT 等对照基准 | **研究对照**；核心状态默认不用黑盒 DLKT |
| [agentixgarage/learnforge](https://github.com/agentixgarage/learnforge) MIT | 桌面自适应学习 | “看完视频≠掌握”；掌握后自动进入 SRS | 吸收原则；**丢弃徽章/证书**（违宪） |
| [SaplingLearn/Sapling](https://github.com/SaplingLearn/Sapling) | 学伴 + 活的知识图谱 | 图谱可视化掌握；测验后更新节点 | 吸收可视化与“测后更新”；**不做成 LMS/聊天优先** |
| [fkx816/adaptcard](https://github.com/fkx816/adaptcard) | API-first SRS + AI 出题 | 调度与内容解耦；会话生命周期 | 吸收“引擎与内容分离” |
| PaddleOCR / PaddleOCR-VL Apache-2.0 | OCR / 版面 | 中文试卷、公式、表格 | **错题入口必须复用**，禁止自研 OCR |
| Google OR-Tools Apache-2.0 | 约束求解 | 时间窗、冲突、资源约束 | **时间预算/排程必须复用** |
| NetworkX BSD | 图计算 | 前置路径、可达性、缺口传播 | MVP 知识图谱计算层复用 |

中文错题开源（`xiaozhejiya/error_correction`、`tjunsh/ai-wrong-notebook`、`aymwoo/E-Bu` 等）：

- 精华：拍照 → 视觉/OCR → 结构化 → 错因 → 相似题。
- 缺陷：多数停在“智能收藏 + 生成题”，**没有** Evidence→Mastery→Goal 内核。
- 态度：**吸收流水线，不复用其领域模型与积分式掌握。**

### 6.2 商业/经典产品对照

| 产品 | 特点 | 可吸收 | 明确不抄 |
|---|---|---|---|
| Anki | 卡片 SRS 之王 | 复习队列 UX、评分 1–4 与 FSRS 对齐 | 闪卡即产品 |
| SuperMemo | DSR 记忆模型源头 | 稳定性/可提取性分离 | 封闭算法与树状知识 |
| ALEKS | Knowledge Space Theory | “外缘”可学集合 | 封闭；忽略能力维度 |
| Carnegie MATHia / Cognitive Tutor | 步骤级 ITS + BKT | 脚手架、技能模型 | 封闭内容 |
| Khan Academy Mastery | 掌握关卡 | 掌握≠观看 | 课程目录驱动 |
| Khanmigo | AI 导师 | Socratic 教学 | 聊天外壳 |
| Duolingo | 自适应会话 | 难度与心流 | 连胜/宝石（违宪） |
| 松鼠 AI | 纳米级知识图谱 | 细粒度知识点 | 封闭；易树状化 |
| 作业帮 / 猿辅导 | 拍照搜题 | 图像入口体验 | 搜题市场，无掌握内核 |

### 6.3 复用总原则

> **复用引擎，不复用产品。**  
> 产品形态从第一性原理设计（Constitution）；记忆、掌握估计、OCR、排程等已有高质量开源的，**禁止自行发明**。

完整登记见 [AILOS_PHASE0_DECISIONS.md](./AILOS_PHASE0_DECISIONS.md) §复用注册表。

---

## 7. 产品原则 → 机制（摘要）

| # | 原则 | 产品机制 |
|---|---|---|
| P1 | Goal First | 无 Active Goal 则系统只允许诊断与目标设定，不允许无目标刷题 |
| P2 | Knowledge First | 所有 Task/Question/Mistake 必须绑定 KnowledgePoint |
| P3 | Mastery First | UI 主指标是 Mastery/Goal Risk，不是完成百分比 |
| P4 | Evidence Driven | 无 Evidence 不得更新 Mastery |
| P5 | AI Native | AI 贯穿教、诊、评、伴；但不写内核状态 |
| P6 | Adaptive | 每次 Evidence 后可触发 Plan Adaptation |
| P7 | Learning Science Based | 每条机制必须能追溯到理论（见科学蓝图） |

---

## 7a. 学生视图显示原则 `[P1 构建]`

面向学生的界面遵守下列显示纪律（试用反馈固化）：

1. **禁止英文术语、缩写、节点 ID 出现在学生主文案**（如 Recall、ALG-QUAD-L4-disc、Drum、Buffer）。一律使用中文名 + 人话解释；技术 ID / 算法版本仅出现在调试层。
2. **输入以拍照为主、打字为辅**；语音对话为产品方向（Phase 2 落地，Phase 1 可占位）。
3. **陪伴文案禁止「解释机制」的元话术**（如「不会催你打卡」「不做催促」），直接以温和语气对话。
4. **进度条仅表示「今日任务执行事实」**，禁止包装为掌握度或成就。
5. **每日一句**为温和文案库，可关闭，**不绑定奖励**（禁止积分/徽章/签到挂钩）。

产品对外品牌名：**Redmancy**；开发代号 **AILOS**（仓库/包/文档文件名不变）。见 [GLOSSARY.md](./GLOSSARY.md)。

---

## 7b. 目标画像 `[P1 构建]`

目标画像把 Goal（`target_school` + `subject_target_profiles`）可视化为**覆盖式进展**，而不是分数榜。

### 设计原则

1. **覆盖式展示**：按 L4 技能单元「已点亮 / 未点亮」；可附区间与周趋势；**禁止**展示单点分数差距（如“还差 N 分”）。
2. **学生视图**：不出现分数缺口；`reference_cutoff` 与差距细节仅家长视图（本 Phase **不建**家长视图）。
3. **情绪联动**：当 `emotion_state.anxiety` 超阈时，目标画像卡弱化为「本周前进方向」（不强调未点亮密度）。
4. **色阶语义（权威）**：按每个 L4 技能单元**【已验证的最高 Bloom 层级】**着色；层级数据来自 KP×Skill 矩阵。色阶为**单色相绿阶**：
   - 灰 = 未开始
   - 浅绿 = 记忆（recall）
   - 绿 = 理解（understand）
   - 深绿 = 应用（apply）
   - 墨绿 = 分析（analyze）  
   **禁止用红色表示掌握不足**（红 / 黄 / 绿仅属学习缓冲 Buffer）。
5. **板块全绿**：该板块全部目标 L4 达到 `subject_target_profiles` 中的**【目标层级】**，不是达到绝对最高 Bloom；目标层级按考纲权重设定，防止低权重知识点过度学习。
6. **聚合色阶（权威，2026-08-16 批准）**：有下层的 L1/L2/L3 列按**达标覆盖率**着色，与叶子共用同一套单色相绿阶色标，仅绑定语义不同：
   - 覆盖率 = `达标叶子数 / 叶子总数`；**叶子** = L4 技能单元；无 L4 时末级 L3/L2（`l2_fallback`）自身即叶子
   - **达标** = 达到 `subject_target_profiles` 目标层级（同原则 5），非绝对最高 Bloom
   - 分档：灰 = 0%；浅绿 = 1–33%；绿 = 34–66%；深绿 = 67–99%；**墨绿 = 仅 100%**（与原则 5「板块全绿」互为排他语义：墨绿 = 全部叶子达标）
   - 聚合色**必须**与「已达标 x/y」计数同屏出现，颜色不单独承担信息
   - 禁止用红 / 黄表达覆盖不足；anxiety 超阈时聚合色随目标画像卡一并弱化
   - 组件禁止自造透明度 / 色阶；色标与分档仅此一处定义

### 与 Twin / 知识地图

Twin 展示目标画像卡；知识地图 L4 列复用同一绿阶色语言，L1/L2/L3 列按原则 6 的聚合色阶着色，并采用**逐层钻取**（左→右，仅展开选中节点的下层）。关系不以全量列表平铺：学生主视图以**选中节点局部网**（ego graph，1–2 跳：父链 / 子层 / 前置 / 后继）网状图呈现，节点着色同原则 4/6，边不着掌握色、仅按类型给中文标签与线型（学生视图只暴露有教学意义的边类型子集）；全量边列表与全网图仅调试层可见。实现见 Task Package **TP-00C**（mock）及后续 TP-05 / TP-10 / TP-11 / TP-20。

---

## 8. MVP 边界（产品）

**MVP 必须有：**

- 一个可验证 Goal（仅深圳初中数学）
- 领域支持五学科×两学段；Phase 1 **仅启用** `sz_junior_math` 内容包（不是领域禁令）
- 诊断 → 计划 → 学习 → 评估 → 证据 → 掌握 → 再计划
- FSRS 复习队列
- BKT/规则混合的 Mastery
- 错题最小闭环（图入 + 诊断 + 变式 + 再评）
- AI Tutor 的 Teacher / Examiner 两角色（文本+图片）
- 全链路事件审计

**MVP 不做：**

- 班级/学校 LMS
- 签到积分徽章
- 以 DLKT 为唯一掌握源
- 无目标的内容广场
- 家长社交
- 自研 OCR / 自研 SRS 公式

---

## 9. 与当前仓库

无旧产品实现。README 不构成产品定义。  
本文件取代任何“先做页面/先做表”的冲动。
