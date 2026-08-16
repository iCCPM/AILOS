# Phase 0 决策、冲突与复用

**Status:** Phase 0 + 0.5 补丁  
未批准 Phase 0.5 前禁止编码。

Amendment 001 已冻结：深圳 / 初中 / 数学 / 北师大版 / 深圳中考。  
OD-PERSONA（范围）、OD-CONTENT 已关闭。内容策略现行文件为 Content Engine。  
Amendment 002：学科领域解冻；Phase 1 仅启用数学包。  
Amendment 003（2026-08-16 批准）：Internet 层升级为 `[P1 构建]` 空闲时段自动采集；取消 robots/ToS 前置门槛，仅保留可配置 crawl_policy 工程自我保护。

---

## 1. 仓库审查结论

| 项 | 事实 |
|---|---|
| 已实现 | 无业务实现 |
| 实际架构 | 无 |
| 文档描述 | Constitution + 空 README |
| 文档 vs 代码 | 无代码可不一致 |
| 可保留代码 | 无 |
| 应废弃代码 | 无 |
| 缺失能力 | 全部产品能力 |

这是 Constitution 定义的 **Greenfield**。不存在“迁就旧代码”的实现冲突。

---

## 2. Conflicts

### Conflict C-DOC-SET

**Current Implementation:** Constitution 要求生成 `docs/01_`–`20_` 约 100–150 页独立长文，并另建 Review Agent。本执行指令要求生成 `AILOS_*.md` 共 13 个文件。

**Constitution Requirement:** 20 个编号文档作为输出。

**Impact:** 两套目录会变成双重 Source of Truth。

**Recommended Resolution:** 以本目录 `AILOS_*.md` + `INDEX.md` 为唯一 SoT；Constitution 主题全部映射覆盖（见 INDEX）。不创建 01–20 平行文件。

**Decision Required:** YES（请确认文档集）

---

### Conflict C-FIRST-PRINCIPLES-VS-REUSE

**Current Implementation:** 执行指令要求搜索 GitHub 竞品、吸收精华、能复用则不自研。

**Constitution Requirement:** “禁止复制现有教育产品”“从第一原则重新设计”“忽略任何历史实现”。

**Impact:** 若理解为禁止使用 FSRS/BKT/OCR，将违反科学与工程常识，并与 Mastery/Forgetting 要求冲突。

**Recommended Resolution:**

- **产品形态、优化目标、游戏化、领域模型**：第一性原理，不抄 LMS/刷题 App。
- **算法与基础设施**：复用成熟开源引擎（FSRS、BKT、PaddleOCR、OR-Tools、NetworkX）。

**Decision Required:** YES（请确认“复用引擎不复用产品”）

---

### Conflict C-USER-VS-TWIN

**Current Implementation:** 任何可登录系统都有 Account。

**Constitution Requirement:** 不要设计 User，设计 Student Digital Twin。

**Impact:** 若字面取消身份，无法多设备与安全。

**Recommended Resolution:** Account 属 Identity 基础设施；产品一等公民是 Student + Twin。禁止 User 积分画像。

**Decision Required:** NO（Phase 0 默认按此处理，可推翻）

---

### Conflict C-PAUSE-VS-FORGETTING

**Current Implementation:** 无。

**Constitution Requirement:** 暂停目标 vs 间隔重复仍到期。

**Impact:** Paused 时若完全停止复习，违背遗忘科学；若强推复习，违背 Goal First 的暂停语义。

**Recommended Resolution:** OPEN `OD-PAUSE-FSRS`：提案为 Paused 仍保留低优先级 Recall，文案改为“保住已会的”，不推进新知识。

**Decision Required:** YES

---

## 3. 废弃的旧设计

无代码级旧设计。

**明确废弃的常见教育产品设计（即使从未写入本仓库）：**

- 完成率当掌握
- 章节树当知识结构
- 会/不会二分
- 错题收藏夹
- 签到/积分/徽章
- LLM 直接改掌握分数
- Web 直写领域表
- 自研 SRS 公式、自研 OCR 引擎、自研通用约束求解器

---

## 4. 开源复用注册表

| 组件 | 项目 | License | AILOS 用法 | 禁止 |
|---|---|---|---|---|
| 间隔重复 | ts-fsrs / py-fsrs | MIT | Forgetting Engine | 自写 SM-2 当生产 |
| 掌握估计 | pyBKT 或 OATutor BKT 算法移植 | MIT | p_know | 正确率当 Mastery |
| ITS 机制 | OATutor | MIT | 掌握门、最弱技能选题、脚手架思路 | Fork 整站 |
| OCR | PaddleOCR / VL | Apache-2.0 | 错题入口 | 自研识别器 |
| 排程 | OR-Tools | Apache-2.0 | Time Budget | 手写冲突回退当主求解器 |
| 图计算 | NetworkX | BSD | 前置闭包 | 用树 rollup 代替 |
| KT 研究 | pyKT | 视许可证 | 离线对照 | 生产唯一真相 |
| 编排 | LangGraph 等 | 视许可证 | AI 工具图 | 自主改内核 |
| 错题 App | E-Bu 等 | 各异 | 仅吸收流水线 UX 要点 | 复制领域模型 |

**不 Fork 为产品壳：** LearnForge、Sapling、Anki、各类错题本整仓。

---

## 5. OPEN DECISIONS

| ID | 问题 | 提案 | 阻断 Phase 1？ |
|---|---|---|---|
| OD-DOC-SET | 文档集以哪套为准 | 本 AILOS_* 目录 | 否（已按此写） |
| OD-REUSE | 复用引擎是否批准 | 是 | **是** |
| OD-PERSONA | 主用户 | **关闭：深圳初中生** | 否 |
| OD-STACK | 语言与单体/多仓 | 见下 | **是** |
| OD-GRAPH-DB | Postgres 边表 vs Neo4j | MVP: Postgres + NetworkX | 否 |
| OD-MASTERY-BLEND | 展示用 scalar 公式 | 0.45 p_know + 0.35 R + 0.20 transfer | 否（可用占位，测必须钉版本） |
| OD-EVIDENCE-WEIGHTS | 权重表 | Data/Evidence 文档初值 | 否 |
| OD-FSRS-GRAIN | FSRS 卡片粒度 | 每 (student, knowledge_point, competency=Recall) 一张；题目级可选 | 否 |
| OD-TARGET-R | FSRS 目标保留率 | 0.90 | 否 |
| OD-EDGE-CANONICAL | Successor 是否冗余存储 | 只存 Prerequisite，Successor 派生 | 否 |
| OD-PAUSE-FSRS | 暂停目标时是否复习 | 低优先级 Recall | 否 |
| OD-PARENT | 家长角色 | MVP 不做 | 否 |
| OD-TEACHER | 教师/班级 | MVP 不做 | 否 |
| OD-MVP-VOICE | 语音 | Phase 4+ | 否 |
| OD-ORCH-FRAMEWORK | LangGraph vs 自研薄编排 | 薄编排 + 官方 SDK，避免重框架 | 否 |
| OD-CONTENT | 知识点与题从哪来 | **关闭：见 AILOS_CONTENT_ENGINE.md** | 否 |
| OD-TRANSFER-N | Achieved 前 Transfer 证据数 | ≥1 当存在 Transfer 边 | 否 |
| OD-COMPANION-RETENTION | 对话保留期 | 待隐私政策 | 否 |
| OD-STACK 详情 | | **提案：Python 领域+引擎（FSRS/pyBKT/OCR/OR-Tools 友好）+ TypeScript Web。** 单体仓库 `apps/web` `apps/api` `packages/` | **是** |
| OD-DEPLOY | 部署形态与数据库引擎（owner 2026-08-16 裁决） | **关闭：VPS 部署；数据库维持 OD-GRAPH-DB 的 Postgres（不做 SQLite 偏离），psycopg 驱动依赖已批准。** 阶段一聚焦单学生（中考方向）真实试用；多账号/多家庭工作项列为阶段二、暂不立项（工作项清单权威见 `AILOS_TASK_PACKAGES.md`「阶段二候选」） | 否 |

---

## 6. 已拍板（Phase 0 默认，可在审阅推翻）

1. 完成 ≠ 掌握。
2. 知识用图，7 类边。
3. 知识 ≠ 能力（Bloom）。
4. Mastery 连续向量 + 快照，BKT + FSRS 分工。
5. Web 不写领域内核。
6. 禁止积分徽章签到。
7. 错题必须闭环到再评估。
8. Greenfield，无旧代码迁移。
