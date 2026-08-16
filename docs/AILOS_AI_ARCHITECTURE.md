# AI 架构

**Status:** Phase 0 Canonical  
AI Native ≠ 用 LLM 驱动一切。AI 是教学与理解的一等能力，不是内核账本。

---

## 1. 为什么需要 AI（总则）

需要 AI 的充分条件（满足其一）：

1. 输入是非结构化（自然语言、图像、语音、解题过程）。
2. 输出是解释、生成、教学对话，且无法用模板穷尽。
3. 需要把 messy 世界**提议**成结构化对象。

不需要 AI 的情况：

- 时间运算、状态机、权限、掌握更新、调度可行性、指标。

---

## 2. 角色目录

Constitution 要求 AI Tutor 六角色：Teacher / Coach / Examiner / Planner / Companion / Psychologist。  
执行指令还要求分析 Diagnostician / Evaluator。采用 **能力（Capability）** 而非独立微服务 Agent 泛滥。

一个运行时可以切换角色策略，但每次交互必须声明 `role`。

### 2.1 Teacher（教学）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | 讲解、类比、双通道材料无法全部预写 |
| 输入 | 当前知识点、Twin 摘要、错误类型、负荷约束 |
| 输出 | 教学内容、检查问题、下一步练习建议（建议） |
| 可确定性？ | 部分可用模板；开放讲解不能 |
| 错误怎么办 | 学生标记“讲错了”；不改 Mastery；可触发 Examiner 复核 |
| 影响核心状态？ | 否。只产生 LearningEvent / 弱 Evidence（讲解接触 ≠ 掌握） |
| 可审计？ | 是，保存 prompt、模型、输出、引用知识点 |

### 2.2 Coach（元认知教练）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | SRL 策略因人而异 |
| 输入 | BehaviorProfile、目标风险、计划 |
| 输出 | 策略建议（如何计划、何时停） |
| 可确定性？ | 触发条件可规则化 |
| 错误怎么办 | 建议可忽略；Skip 走任务状态机 |
| 影响核心状态？ | 否 |
| 可审计？ | 是 |

### 2.3 Examiner（出题/考官）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | 变式题、开放题评分 |
| 输入 | 知识点、能力层、难度、禁止泄露的目标答案策略 |
| 输出 | 题目草案、评分草案 |
| 可确定性？ | 客观题应优先题库；AI 题必须校验 schema 与知识点绑定 |
| 错误怎么办 | 题目进入隔离区；评分草案人工或第二模型交叉；未 committed 不算 Evidence |
| 影响核心状态？ | **仅当评分 committed** |
| 可审计？ | 必须 |

### 2.4 Planner（计划解释器，不是调度器）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | 把确定性日程翻译成学生能懂的理由 |
| 输入 | 已生成的 Plan（确定性引擎输出） |
| 输出 | 解释、可选的“调整请求”（自然语言 → 约束增量） |
| 可确定性？ | **排程本身必须确定性**（OR-Tools） |
| 错误怎么办 | 调整请求经约束求解失败则拒绝 |
| 影响核心状态？ | 否直接写；成功则新 Plan 版本 |
| 可审计？ | 计划版本 + 解释文本分离存储 |

### 2.5 Companion（陪伴）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | SDT Relatedness，降低羞耻 |
| 输入 | 角色策略、最近挫折事件、**EmotionState（只读）** |
| 输出 | 对话；禁止空泛打卡催促 |
| 可确定性？ | 安全策略规则化（禁羞辱、禁积分话术） |
| 错误怎么办 | 安全过滤器；会话可删个人敏感 |
| 影响核心状态？ | 否 |
| 可审计？ | 是（可对内容做保留策略 OPEN） |

### 2.6 Psychologist（情绪/负荷感知，非医疗）

| 问题 | 答案 |
|---|---|
| 为什么要 AI | 识别过载、回避、焦虑话术 |
| 输入 | 文本/语音线索、行为、**EmotionState（只读）** |
| 输出 | 风险解释 + 建议休息；禁止诊断精神疾病 |
| 可确定性？ | 五维由规则写入；AI 只补充提案 |
| 错误怎么办 | 提案可拒；不写 Mastery |
| 影响核心状态？ | 不直接写 Emotion；提案经规则 |
| 可审计？ | 是；产品声明非医疗 |

### 2.7 Diagnostician（诊断解释）

把 gap 集合变成可读诊断。Gap 集合由图谱+掌握计算。AI 不得新增不存在于计算结果中的“薄弱点”而不标注为假设。

### 2.8 Evaluator（评价）

开放响应评分。必须 `proposal → commit`。双人/双模型不一致则 Dispute。

### 2.9 能力域（Phase 0.6 显式化）

六角色仍是交互 persona。能力域是可复用的技能切片，一次交互可声明 `role` + `capability`。

| 能力域 | 对应 persona | 输入 | 输出 | 确定性边界 |
|---|---|---|---|---|
| Diagnosing | Diagnostician / Teacher | Twin、图谱、错题 | 解释；不得发明正式 gap | Gap/Drum 由引擎算 |
| Reviewing | Examiner 交叉 / 人工 | AI 产物（题、评分、标签） | 通过/驳回/Dispute | 未过审不入库、不算 Evidence |
| Generating | Examiner | L4、根因族、难度 | 题目/变式草案 | Content Engine 流水线 |
| Curating | （治理，可无对话角色） | 内容项、重复指纹 | 标签修订、下架建议 | published 仅 QA 门 |
| OCR Analysis | 工具 + Teacher/Examiner | 图像 | 结构化文本提案 | PaddleOCR+校验；低置信 Dispute |

---

## 3. 运行时结构（逻辑，非代码）

```text
Client
  → Application API（鉴权、限流）
    → Learning / Goal / Mistake 应用服务
      → Domain（状态机、不变量）
      → AI Orchestrator（仅调用）
           ├─ Policy（角色、安全、PII）
           ├─ Model Router
           ├─ Tool: OCR（PaddleOCR）
           ├─ Tool: STT/TTS（可插拔）
           └─ Output Validator（JSON schema / 知识点 ID 存在性）
      → Evidence Pipeline
      → Deterministic Engines（FSRS / BKT / OR-Tools）
```

禁止：Web 直连模型后写数据库掌握字段。  
禁止：每个角色一个永久自主 Agent 循环改计划。

编排框架：**可复用 LangGraph/同类** 做有限状态的工具调用图，但图的“落账节点”必须是领域命令。OPEN：`OD-ORCH-FRAMEWORK`。

---

## 4. 多模态

| 模态 | 用途 | 复用 |
|---|---|---|
| Text | 教学与对话 | 模型供应商可插拔 |
| Image | 错题、手写、几何图 | PaddleOCR-VL / 视觉模型；OCR 不自研 |
| Voice | 讲解、口语提取 | 现成 STT；评分走 Evaluator 提案 |

MVP：Text + Image。Voice 为 Phase 后段。OPEN `OD-MVP-VOICE`。

---

## 5. AI 错误的产品语义

| 错误类 | 处理 |
|---|---|
| 幻觉知识点 | Validator 拒绝；不创建节点 |
| 错判对错 | Dispute；Mastery 回滚靠新 Evidence，不静默改历史 Snapshot（新快照） |
| 有害/医疗越界 | 过滤器 + 固定话术 |
| 教学错误 | 学生/审核标记；降低该材料权重 |

---

## 6. 不创建的 Agent

不为“显得 AI 化”创建：

- 自动刷 DAU 的运营 Agent
- 自动发徽章 Agent
- 不可审计的“总控超级 Agent”
