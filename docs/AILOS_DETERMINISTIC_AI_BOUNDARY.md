# 确定性 / AI 边界

**Status:** Phase 0 Canonical  
**原则：** LLM 可以建议、解释、生成、分析，但不能成为不可审计的核心业务状态源。

核心状态必须：

```text
reproduce · audit · test
```

---

## 1. 分类表

### 1.1 Deterministic（必须）

| 能力 | 原因 | 建议实现 |
|---|---|---|
| 时间计算与时区 | 复习间隔、会话时长 | 标准库 |
| 任务/目标/评估状态机 | 合法性 | 领域代码 |
| 约束评分与 Drum 选择 | TOC 内核 | Constraint Engine 纯函数 |
| 关键链与缓冲颜色 | CCPM 内核 | 图算法 + 掌握差 |
| 浪费标签 / 方差 | Lean / Six Sigma | 规则引擎 |
| EmotionState 五维 | 行为规则 + 衰减 | emotion-rule:v1 |
| 学校优先级 | 考试→作业→Forgetting/红缓冲→Drum→链（权威见 SCHOOL_CONTEXT §3） | Planning 规则 |
| 时间窗装载 | 计划必须可执行 | **OR-Tools（仅排程，不选知识点）** |
| Mastery / BKT 更新 | 核心状态 | **pyBKT** 或标准 4 参数实现 + 固定参数版本 |
| FSRS 调度 | 遗忘 | **ts-fsrs 或 py-fsrs** |
| 指标与快照 | 审计 | 纯函数 |
| 权限与数据一致性 | 安全 | 领域+DB 约束 |
| 图谱遍历、前置闭包 | 诊断 | **NetworkX** 或等价 |
| Evidence 权重应用 | 公平 | 配置化规则表 |
| 客观题判分 | 可复现 | 规则 |

### 1.2 AI（允许，且默认不写内核）

| 能力 | 落账方式 |
|---|---|
| 解释、教学对话 | 只写 AIInteraction 事件 |
| 题目解析、步骤讲解 | 事件；不自动掌握 |
| 内容生成 | 进入草稿；校验后才成为 Question |
| 语音/图像理解 | 结构化提案 |
| 陪伴、情绪话术 | 事件 |

### 1.3 Hybrid（AI 提议 + 确定性提交）

| 能力 | AI 侧 | 确定性侧 |
|---|---|---|
| 学习诊断 | 解释、假设 | Gap 集合来自图谱+Mastery |
| 学习计划 | 解释、改约束的自然语言 | OR-Tools 生成 Plan |
| 难度判断 | 文本特征 | 与 Twin 难度模型/FSRS D 对齐校验 |
| 学生状态解释 | 自然语言 | 数字来自 Snapshot |
| 错题分类 | 错误类型提议 | 类型枚举校验；低置信 Dispute |
| 开放题评分 | 分数/证据提议 | commit 策略、抽检 |
| OCR | 文本/版面 | 人工确认入口；绑定知识点规则 |

---

## 2. 写权限矩阵（内核）

| 对象 | Web UI | AI | Engine | 学生命令 |
|---|---|---|---|---|
| LearningEvent | 否（经 API 命令） | 可产生交互事件 | 可产生系统事件 | 产生行为事件 |
| Evidence committed | 否 | 否 | 是 | 否 |
| Mastery / Snapshot | 否 | 否 | 是 | 否 |
| Plan 正式版 | 否 | 否 | 是 | 可请求重排 |
| Goal 状态 | 否 | 否 | 是 | 可暂停/放弃命令 |
| Knowledge Graph 节点定义 | 否 | 否（草案除外） | 治理流程 | 否 |

**禁止：Web 直接修改 Domain 内部状态。**

---

## 3. 审计日志最低字段

每次 Hybrid commit：

- `command_id`, `actor`（system/student/reviewer）
- `model_id`, `prompt_hash`, `output_hash`
- `validator_version`
- `twin_version_in`
- `state_diff` 引用的 snapshot id

重放：不用模型，只用已 commit 的 Evidence 与引擎参数。

---

## 4. 测试策略

| 层 | 测试 |
|---|---|
| Deterministic | 单测、属性测试、黄金向量 |
| AI | 契约测试（schema）、安全回归、抽样黄金教学案例（非内核） |
| Hybrid | “坏 AI 输出被拒” + “好输出经校验后状态变化可重放” |

---

## 5. 系统逻辑架构（Phase 0）

```text
┌─────────────────────────────────────────────┐
│  Apps (Web / future mobile)                 │
│  只发 Command / Query                       │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│  Application Layer                          │
│  鉴权、DTO、编排、幂等                      │
└───────┬──────────────────────────┬──────────┘
        │                          │
        ▼                          ▼
┌───────────────┐          ┌───────────────┐
│ Domain        │          │ AI Adapter    │
│ Aggregates    │◄─commit──│ Orchestrator  │
│ Invariants    │          └───────────────┘
└───────┬───────┘
        │ events
        ▼
┌─────────────────────────────────────────────┐
│ Engines: FSRS · BKT · OR-Tools · Graph      │
│ Evidence · Mastery · TimeBudget · Mistake   │
└─────────────────────────────────────────────┘
```

技术栈选型见 Decisions `OD-STACK`。无论选何种语言，**边界不随语言改变**。
