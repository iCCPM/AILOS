# Learning Science Blueprint

**Status:** Phase 0 Canonical（Phase 0.5：机制必须服从 Drum / 关键链，否则视为浪费）  
总装见 [AILOS_THEORETICAL_FRAMEWORK.md](./AILOS_THEORETICAL_FRAMEWORK.md)。  
禁止理论综述停在论文名。每一条必须落到机制与指标。

格式统一：

```text
理论 → 设计原则 → 产品机制 → 系统能力 → 可测指标
```

---

## 1. 记忆科学

### 1.1 Retrieval Practice / Testing Effect

- **原则：** 主动回忆优先于再学习。
- **机制：** Planner 在遗忘队列非空时，优先插入 Recall 任务；禁止用“再看一遍讲解”替代提取。
- **系统：** Learning Planner + Assessment（低桩提取题）+ FSRS 队列。
- **指标：** Recall 任务占比；SpacedCorrect 数量；R(t) 分布。

### 1.2 Spaced Repetition

- **原则：** 在可提取性下降到目标保留率附近再练，而不是固定每天 20 张。
- **机制：** 复用 **FSRS**；目标保留率可配置（默认 0.9 属 OPEN）。
- **系统：** Forgetting Engine。
- **指标：** 到期未复习率；复习后 R 回升；负荷（每日到期数）稳定性。

### 1.3 Interleaving

- **原则：** 相关技能交错，避免题型组块造成虚假掌握。
- **机制：** 同一 Session 内按图上 Related/Transfer 边交错选题；禁止整页同一题型直到“完成”。
- **系统：** Item Selector（确定性启发式，可吸收 OATutor 最弱技能优先，再加交错约束）。
- **指标：** Session 内知识点熵；Variant/Transfer 成功率相对 blocked practice 的差异（实验）。

### 1.4 Desirable Difficulties

- **原则：** 任务难度落在 Twin 的最近发展区，过易无证据，过难伤负荷。
- **机制：** 难度匹配预测；失败后脚手架，而不是立刻降到“看答案”。
- **系统：** Prediction.task_difficulty + Tutor 脚手架策略。
- **指标：** 首次独立正确率落在目标带（如 0.6–0.8）；提示依赖率。

### 1.5 Deliberate Practice

- **原则：** 针对缺口的有反馈练习，不是时间堆积。
- **机制：** Diagnosis 的优先集合驱动 Practice；Feedback 必须指向知识/错误类型。
- **指标：** 练习项与 Gap 集合的覆盖率。

---

## 2. 认知科学

### 2.1 Cognitive Load Theory / Working Memory

- **原则：** 外在负荷要降，生成负荷要保。
- **机制：** TimeProfile + 会话长度上限；新概念讲解用 Dual Coding（图文）；一次 Next Action 只推一个主任务。
- **系统：** Time Budget Engine；Tutor 材料模板。
- **指标：** 会话中途放弃率；超时率；自报负荷（可选，非必须）。

### 2.2 Forgetting / Long-term Memory

- **原则：** 掌握是带时间的状态。
- **机制：** FSRS R 进入 Twin Prediction；Goal 风险计算必须含遗忘，而不是假设学会了就一直会。
- **指标：** 目标日前高风险节点数。

### 2.3 Chunking / Schema / Dual Coding

- **原则：** 知识图谱边（Contains/Derived/Equivalent）表达图式，而不是目录树。
- **机制：** 教学先激活相关图式节点；双通道材料。
- **指标：** TransferCorrect 在含 Transfer 边的节点对上的发生率。

### 2.4 Attention / Metacognition

- **原则：** 系统要外显“我现在在练什么、为什么、怎么算会了”。
- **机制：** 任务开始展示目标知识点与成功标准；结束后展示 Evidence 类型，而不是分数动画。
- **指标：** 学生能否在抽查中说出当前目标（可选调研）；跳过率下降。

### 2.5 Transfer

- **原则：** 变式与新情境是掌握的组成部分。
- **机制：** 计划强制包含 Transfer 项（目标节点存在 Transfer 边时）。
- **指标：** transfer_readiness；Goal Achieved 前至少 N 条 Transfer 证据（规则待定 OPEN）。

---

## 3. 教育心理学

### 3.1 Mastery Learning

- **原则：** 未掌握不推进依赖后续；但用图而不是单元锁死。
- **机制：** 后继节点进入 New 学习的门槛 = 前置闭包的 p_know/R 阈值。吸收 OATutor 掌握门，**丢弃**其课程线性假设。
- **指标：** 前置未掌握却大量练习后继的违规次数 = 0。

### 3.2 Formative vs Summative Assessment

- **原则：** 形成性评估服务适应；总结性评估服务 Goal 判定。
- **机制：** Assessment.purpose 枚举；总结性评估限制提示。
- **指标：** 两类评估的证据权重不同且可测。

### 3.3 Scaffolding / ZPD

- **原则：** 帮助可撤。
- **机制：** 提示层级 0..k；层级升高则 IndependentCorrect 不可得。
- **指标：** 脚手架撤除曲线（同节点提示次数随时间下降）。

### 3.4 Self-Regulated Learning / Goal Setting / Feedback

- **原则：** 学生可见目标、计划、证据，可拒绝计划（产生 Skip 事件）。
- **机制：** 计划解释；Skip 有代价（Goal 风险上升）但允许自主（SDT）。
- **指标：** 自主调整率 vs 纯顺从；Goal 达成。

### 3.5 Feedback

- **原则：** 反馈针对任务与过程，不针对人格；禁止羞辱与空泛“加油”。
- **机制：** Tutor 反馈模板绑定错误类型与知识点。
- **指标：** 反馈后下一次独立正确的提升。

---

## 4. 游戏设计（禁止积分徽章签到）

Constitution 要求研究 MDA / Octalysis / Flow / Hook / Bartle / SDT，同时禁止廉价游戏化。

### 4.1 MDA

- Mechanics：任务、提取、掌握图、时间盒。
- Dynamics：缺口被填上、遗忘被拦住、计划改写。
- Aesthetics：competence、discovery，而不是 collection。

### 4.2 Flow

- 难度匹配 Desirable Difficulties。
- 指标：会话时长适中 + 成功率带内。

### 4.3 Self-Determination Theory

- Autonomy：可选任务顺序（在约束内）、可暂停目标。
- Competence：掌握图变亮，不是 +10 分。
- Relatedness：Companion 角色，不做社交排行榜（排行榜 = 变相积分）。

### 4.4 Octalysis（只用合规核）

允许：发展与成就（掌握）、意义（Goal）、创造（Create 层任务）、未知（适量交错）。  
禁止：稀缺诱导、损失厌恶打卡、社交比较排行。

### 4.5 Hook Model 的合法用法

- Trigger：到期 Recall / Goal 风险，而不是“你断签了”。
- Action：一个 Next Action。
- Reward：看见证据与掌握变化。
- Investment：Twin 变准确（数据投资），不是养成皮肤。

### 4.6 Bartle

默认 Killer 导向（排行碾压）不作为设计。Achiever → 掌握图；Explorer → 图谱探索；Socializer → Companion。不按玩家类型做成付费标签。

### 4.7 Motivation Engine（替代积分）

系统能力：

- 目标进度以 **证据充分的掌握闭包** 显示；
- 连续学习不奖励，**中断后的温和重接**（减少羞辱）；
- 过载时建议停止（Flow / Load），这是功能不是惩罚。

可测指标：Goal 达成率、非强制性回访、提示依赖下降。  
**不是** DAU、不是 streak。

---

## 5. 理论覆盖清单（Constitution）

| 理论 | 已转化 | 主机制 |
|---|---|---|
| Retrieval Practice | 是 | Recall 任务 |
| Spaced Repetition | 是 | FSRS |
| Interleaving | 是 | Item Selector |
| Deliberate Practice | 是 | Gap 驱动练习 |
| Mastery Learning | 是 | 前置闭包门槛 |
| Desirable Difficulties | 是 | 难度匹配 |
| Working Memory / CLT | 是 | 时间与单行动 |
| Forgetting Curve | 是 | FSRS R |
| Chunking / Schema | 是 | 图谱边 |
| Dual Coding | 是 | 材料模板 |
| Formative/Summative | 是 | Assessment.purpose |
| Scaffolding / ZPD | 是 | 提示层级 |
| SRL / Goal / Feedback | 是 | Twin 可见 + 可拒绝计划 |
