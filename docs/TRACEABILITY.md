# 可追溯矩阵

**Status:** Phase 0 Canonical

```text
Product Constitution
  → Product Principle
    → Business Rule
      → Domain Model
        → Requirement
          → Implementation (Phase 1)
            → Test
```

任何实现代码必须能回答：为什么存在？对应哪条原则与规则？

---

## 原则 → 规则 → 模型 → 需求 → 测试（MVP）

| ID | 原则 | 业务规则 | 领域 | 需求 | 测试 |
|---|---|---|---|---|---|
| T-P1 | Goal First | 无 Active Goal 不得进入无目标刷题主路径 | Goal, Planning | R-GOAL-01 | TP-00C：目标画像覆盖式展示；无 Goal 时 Next Action = 设定目标；**TP-11：** LearningGoal/Objective 状态机（Draft→Active→{Paused,AtRisk}→Active、→Achieved、→Abandoned；非法迁移抛错）；Draft→Active 三件套（success_criteria + domain_ids + time_policy_ref 占位）；`subject_target_profiles.subject` ∈ `enabled_subjects`（A 可建数学 / B 空启用拒绝创建，无硬编码学科禁令）；Achieved 仅总结性 Evidence + Mastery 阈值（+ 配置 Transfer），**任务全完成≠Achieved**（§8 反向验收）；事件名严格 EVENT_MODEL §1 Goal 目录 |
| T-P2 | Knowledge First | Task/Question/Mistake 必须绑定已发布 KnowledgePoint | Knowledge, Learning | R-KG-01 | 无绑定对象无法 Assigned |
| T-P3 | Mastery First | UI 主指标非完成率；Completed ≠ Mastery | Mastery, Task | R-MAS-01 | TP-09：TaskCompleted 无 Evidence 时 BKT/`p_know` 与 Snapshot 不变（`on_task_completed` 显式 no-op）；仅 committed Evidence 可步进；**TP-14：** LearningTask 状态机（Planned→Available→InProgress→Completed；Available/InProgress→Skipped需确认 / Expired）；Completed 不复活（再练=新 Task）；`complete` 仅产出 `PendingEvidenceProposal` 入口、对接 `on_task_completed` no-op；任意 TaskCompleted 序列属性测试 mastery 零变化；Session 开合发 StudySessionStarted/Ended，时长 TimeOnTask 权重 0 进不了 BKT/FSRS；TaskSkipped 仅调 TP-11 `mark_at_risk` |
| T-P4 | Evidence Driven | 无 committed Evidence 不更新 Mastery | Evidence | R-EVD-01 | TP-07：Proposed→Committed 状态机；权重表 `evidence-weights:v1` 确定性（TimeOnTask=0）；无 commit 时 Mastery/mastery_competency 门禁拒绝；事件仅经 TP-03 append-only store |
| T-P5 | AI Native | 六角色可用；AI 不写内核 | AI | R-AI-01 | **TP-18：** 角色+能力域注册表（Teacher/Coach/Examiner/Planner/Companion/Psychologist + Diagnosing/Reviewing/Generating/Curating/OCR Analysis/**Collecting**）；未声明 role 拒绝；Output Validator（JSON schema + KP 存在性，虚构知识点拒绝）；坏 JSON 拒绝；审计字段 command_id/actor/model_id/prompt_hash/output_hash/validator_version/twin_version_in/state_diff_snapshot_id（sha256）；提案→`AIProposalCommitted` 唯一落账路径，未 commit 不算 Evidence、mastery 零变化；`AIProposalRejected` 无内核变化；事件严格 AIInteractionCreated/AIProposalRejected/AIProposalCommitted；Model Router/Policy/OCR/STT 可插拔 stub（CI 无外部 LLM）；架构测试禁止 AI 包 import domain 写接口；**TP-19：** Teacher 文本+图片教学（OCR 低置信 Dispute）、Examiner 优先 published 题库否则 Generating 草案经 commit 仅 ParkContentDraft（禁止自动入库/TP-21）；讲解不升掌握（权重表无讲解类且禁新增）；陪伴页 mock→FastAPI 真实 Command/Query；**TP-28：** Model Router 读配置表（角色×能力→provider/model/endpoint/key_ref）；改路由下一次 AI 调用生效；API key 本地存储脱敏回显、禁入事件/日志/审计哈希原文；CI 连接测试全 stub；**TP-31：** `openai_compatible` Chat Completions 适配（httpx）；非 stub 真实 complete/拨测，失败显式报错禁止静默回退 stub；CI MockTransport 零外网；设置页按角色分组+新增能力域路由；**TP-32：** ModelProfile 档案（配一次）；路由改 `profile_ref` 引用；设置中心左侧菜单；连接测试作用于档案且就近反馈；迁移既有 route→档案；保存复用 key_ref 无孤儿 key；**TP-35：** 设置中心五面板面向用户文案全量中文化（`labels.ts` SETTINGS_FIELD_ZH + 复用 AI_ROLE_ZH/AI_CAPABILITY_ZH）；技术字段以「中文（english）」呈现；contracts/API/存储英文枚举与字段名不动；**TP-36：** 学生档案枚举下拉/多选锁定 + `StudentProfileOptionsQuery`；`UpdateStudentProfile` domain 硬校验拒绝非法枚举（`status=error`+field/illegal_values），禁止静默落库；**TP-37：** 启动 hydrate/replay + CORS 白名单；**TP-38：** Collecting（采集抽取）入 AI 路由页；智能采集先走 Collecting 绑定档案，未配置回退 flash 优选；**TP-39：** PG 测试防毁库守卫（DROP/TRUNCATE 仅 ailos_test_*）+ 开发库 canary 存活 |
| T-P6 | Adaptive | Evidence 后可改编计划 | Planning | R-PLN-01 | MasteryUpdated 触发 PlanAdapted 或显式不需要改编的记录 |
| T-P7 | Learning Science | Recall 在遗忘队列非空时优先 | Forgetting, Plan | R-SRS-01 | **TP-13：** 读 TP-08 `fsrs_due_at` 组到期队列；非空时压制 `ChainLearn` 入计划（不重实现 FSRS 调度）；**TP-15（科学蓝图 §1.4/§3.2/§3.3）：** Assessment 状态机 Created→Started→Submitted→Evaluated（+Expired/Disputed）；hint≥1 正确→ScaffoldedCorrect；summative 默认 scaffold=0，违规降权并写入 `validity`；`validity.assessment_purpose` 对接 TP-11 `is_summative_evidence`/Achieved；客观题规则判分、开放题 Hybrid（proposed→规则 commit + EvidenceDisputed）；FSRS EvidenceType→Rating 按蓝图细化 |
| T-G1 | 图谱非树 | 必须支持 7 类边 | KnowledgeEdge | R-KG-02 | TP-04：夹具含 7 类边；`ancestors(FUN-QUAD)` 含关键链；非树-only API；TP-00D 全景 L1/L2 对齐权威清单 |
| T-C1 | 知识≠能力 | Bloom 向量独立 | Skill, Evidence | R-CMP-01 | TP-05：同一 L4 Recall≠Apply 独立取值；`mastery_competency` 为 Bloom 向量（禁止单一 mastery 列）；KP×Skill 为矩阵非 Bloom 子树 |
| T-M1 | 连续掌握 | 0–1 向量 + 快照 | Mastery | R-MAS-02 | TP-09：标准 4 参数 BKT（`bkt:v1`）黄金作答序列 + 不可变 Snapshot；TP-10：`mastery-blend:v1` 展示 scalar（OD-MASTERY-BLEND）写入 Snapshot 元数据；L2 上卷为读模型均值；连续值与证据数同屏 |
| T-F1 | 遗忘引擎 | 复用 FSRS | Forgetting | R-FSR-01 | TP-08：官方 py-fsrs（fuzzing off）适配；官方样例间隔序列与 memo D/S 复现；挂 L4 / 显式 l2_fallback；仅 committed Evidence 可步进 |
| T-T1 | 时间预算 | 禁止硬编码；OR-Tools | Time, Plan | R-TIME-01 | **TP-12：** TimeProfile + OR-Tools 窗装载；**TP-13：** 仅经 `load_windows_with_ortools` 排程并发 `PlanGenerated`/`PlanAdapted`；不可行 → AtRisk / ElevateTime，禁止静默丢缓冲 |
| T-X1 | 错题闭环 | 必须再评才可能 Resolved | Mistake | R-MSK-01 | **TP-17：** Mistake 状态机（Detected→OcrDone→Classified→VariantScheduled→Reassessed→Resolved；Reassessed→Recurring→VariantScheduled；Classified→Disputed→Classified；Resolved→Recurring/`MistakeReopened`）；非法迁移抛错；`error_type` 8 值唯一权威 + 5 根因族可覆写记审计；Careless 未绑 L4 拒绝；Classified 必须已发布 KP（T-P2）；Resolved 门禁 (a) VariantCorrect hint=0 (b) 到期 SpacedCorrect/FSRS Good\|Easy (c) 无同 root_family 未关 Recurring；**仅收藏≠Resolved**；**未再评不得 Resolved**（铁律 7）；复测 due 来自 TP-08 FSRS（禁隔天固定）；到期前再刷不计 (b)；Recurring→概念 ChainLearn/Reassess 计划项；连续≥2→Waste.RepeatError；事件严格 MistakeCreated/Classified/Resolved/Reopened；**TP-22：** PaddleOCR 适配（CI StubOcrTool；P1 本机可 `AILOS_OCR=paddle`，owner 2026-08-18 实证；S2-7 为运行时回归套件，与本机实证分开）；低置信 OCR 不 commit（Detected 保留 + Dispute）；变式选题与 Examiner 同源走 Content Engine `QuestionProjection`/`published`（废除 Examiner `PublishedQuestionBank`）；变式 Generating 仅 ParkContentDraft；错题本页 mock→API + `OpenMistake` 落地 |
| T-GM1 | 禁止廉价游戏化 | 无积分徽章签到实体 | — | R-GAM-01 | TP-00B/00E：mock/契约静态禁止；进度条非掌握度；每日一句无奖励；**TP-20：** Twin/今日/地图真实 API 无 points/badge/checkin/mastery_percent；红缓冲不推无关新课；作答→emotion 规则自动对账 |
| T-D1 | 确定性内核 | LLM 非状态源 | Boundary | R-DET-01 | TP-03：重放两次指纹一致；忽略 ai_raw；GuardedLlm 证明重放不调模型；**TP-25：** Postgres 持久 EventStore 重放列齐全（causation_id/correlation_id/producer_context/schema_version）；mastery_state 与 DATA_EVIDENCE 黄金向量一致；**TP-37：** 启动全量 replay 重建 runtime 投影（重启前后 Query 一致）；**TP-39：** PG 测试防毁库守卫（DROP/TRUNCATE 仅 ``ailos_test_*``）+ domain/api 临时库隔离 + 开发库 canary 存活对账 |
| T-W1 | Web 不写域 | 仅 Command | Interface | R-WEB-01 | TP-06：应用层 QueryGateway + Command 边界；`apps/web` 架构测试禁止 import domain；违规 import 可使测试真实失败；Web 仍可 `mode:mock`（HTTP 接线无独立 TP，见 TASK_PACKAGES TP-00B 说明） |
| T-TOC1 | Constraint First | 同时只有一个 Drum；Score 确定性 | Constraint | R-CON-01 | **TP-16：** `constraint-score:v1` 纯函数 Score=Impact×Urgency×Risk×GoalDependency；Drum=argmax（平局 Exam>Time>Forgetting>Knowledge>Skill>Attention>Motivation）；`is_drum` 至多一条；无 Active Goal → Goal Constraint（缺失目标）/ Next Action=设定目标、无学科 Drum；Forgetting Drum 禁链上 New；Time Drum Elevate 闭集；Exam 不造 KP；Attention 可休息；Waste.LowValue 仅接口标记；无 LLM 入路径；黄金 Twin → 固定 Forgetting Drum；§8 四条测试 |
| T-CCPM1 | Critical Chain First | 无关键链的计划非法 | Planning | R-PLN-02 | **TP-13：** 无链计划校验失败；加权最长路径（非教材章序）；计划项 ⊆ 链 ∪ 缓冲动作；整式→二次函数最小路径夹具 |
| T-BUF1 | Buffer | 消耗=计划掌握−实际掌握；红必须重排 | Buffer | R-BUF-01 | **TP-13：** 链后排程前分配四类缓冲（集中安全时间，禁任务×1.5）；消耗公式 + 红触发 `requires_replanning`；缓冲非自由刷题 |
| T-LEAN1 | Waste | 链外刷题默认拒绝 | Waste | R-WST-01 | LowValue 标签 |
| T-SS1 | Quality | 四种方差可计算；内容准入 | Quality | R-QUA-01 | 未绑定题目不可用；**TP-21 Content Engine：** 九步流水线顺序固定（Ingestion→OCR→Parsing→Normalization→Knowledge Tagging→Deduplication→Difficulty Estimation→Quality Review→Selection）；缺 Tagging 或 Review 失败不得 Selection；`published` 必须挂 L2；缺 L4 须显式 `incomplete_tag` **且 L2 须无已发布 L4 后代（2026-08-17 收紧，owner 批准：有 L4 的 L2 必须挂 L4）**；指纹=题干规范化哈希，重复指纹不得两条 published；采集调度仅空闲窗 + 可配置 `crawl_policy`（默认保守，无 robots/ToS/白名单前置）；站点源可增删；CI 仅 stub/录制夹具离线；Generating 仅 ParkContentDraft 禁止自动入库；**TP-26 采集控制台：** `ContentProgressQuery` 对账 `content_item`/`crawl_fetch_log`；`DiscoverSiteSources` 候选不确认不入注册表；运行时 httpx fetcher（CI StubFetcher）；采集页 `mode:"api"`；**TP-27：** asyncio 调度环窗外不抓；DuckDuckGo HTML search（CI stub）；`content_item_id` 回填；粘贴入库；policy 只读→设置中心；**TP-28：** 设置中心为 crawl_policy/空闲窗/fetcher 唯一编辑入口；控制台只读断言；**TP-30：** 控制台手动 TriggerCrawlOnce（跳过空闲窗，log 标 manual；自动环窗外零抓取不回归）；**TP-33：** 运行时默认 Bing HTML search（`cn.bing.com`，CI stub；`AILOS_CONTENT_SEARCH=ddg` 仍可选）；发现/抓取网络异常→Command `status=error` 分类 detail（禁 HTTP 500）；错误入调度状态区；**TP-34：** browser-use 智能采集适配（ModelProfile；IngestContentPaste 同构提议；max_urls_per_run 硬上限；站点 smart_extract；CI mock 零浏览器） |
| T-SCP1 | Phase 1 启用 | 未启用学科不可派发给该生；节点仍可建模 | Knowledge, Student | R-SCP-01 | TP-02：A 启用数学 / B 空科目不能激活 Goal；TP-04：启用过滤——Physics 等节点可存，不可对学生 A/B 派发（只看 `enabled_subjects` / packs，无硬编码学科禁令） |
| T-EMO1 | Emotion 规则写 | AI 不直接写五维 | Twin | R-EMO-01 | **TP-24：** `emotion-rule:v1` 五维 + 日历衰减（向 0.5）；行为规则写入发 `EmotionStateUpdated`；AI `EmotionProposal` 仅 `hybrid_commit` 且必须挂 `behavior_event_ids`，**无行为事件时提案不落库**（五维不变、无 EmotionStateUpdated）；`anxiety`/`frustration`≥0.7 → Planning 降载（缩短会话、Rest、禁高难 L4 ChainLearn，不改学校/Recall 优先级语义）；深度情感计算仅 `DeepAffectPort` 占位；无积分/徽章补偿；架构测试禁 AI 包 import EmotionService；**TP-20：** 作答/错题/会话上游自动 `ApplyEmotionBehavior`（对账测试），无 AI 直接写路径 |
| T-SCH1 | 学校优先 | 考试 48h / 到期作业 > 系统 New | School, Planning | R-SCH-01 | **TP-13：** `DeclaredSchoolOccupancy`(EXAM_SCHEDULE) 48h 夹具压制无关系统 `ChainLearn`；**TP-23：** 真 `exam_schedule`→occupancy；`homework_item` + `CaptureMistakePhoto` 上传管线；官方课表同步仅架构占位；**TP-29：** 同内核消费 `HOMEWORK` occupancy（到期/24h 将到期），作业与系统 New 冲突时作业胜；**TP-28：** `exam_priority_hours` / `homework_due_hours` 配置化（默认 48/24），改后下一次 Planning 生效，内核无残留硬编码常量名 |
| T-L4 | Mastery 挂 L4 | BKT/FSRS 默认 L4 | Mastery | R-L4-01 | ALG-QUAD L4 独立更新 |

---

## 实现阶段索引

需求在 Phase 1+ 的 Task Package 中落地，见 [PHASE0_COMPLETION_REPORT.md](./PHASE0_COMPLETION_REPORT.md) §Task Packages。每个 Package 必须引用上表 ID。

| 条款 | 落地 TP | 说明 |
|---|---|---|
| C-USER-VS-TWIN | TP-02 | Account（Identity）≠ Student；注册不写掌握 |
| A1（Amendment 002） | TP-02 | 学科可建模；启用只看 `enabled_subjects` / `target_exam`；A/B 夹具 |
| T-D1 | TP-03 | 统一事件信封 + 追加日志 + 确定性重放；事件不可变 |
| T-G1 / T-SCP1 | TP-04 | sz_junior_math L1/L2 + 7 边；启用过滤只看 profile |
| T-C1 | TP-05 | Skill + KP×Skill 矩阵；`mastery_competency` Bloom 向量；Recall≠Apply 独立 |
| T-W1 | TP-06 | 应用层 Command/Query 边界；UI 不得 import domain；架构测试执法 |
| T-P4 | TP-07 | Evidence 状态机 + 权重表；无 commit 不碰 Mastery；事件走统一信封 |
| T-F1 | TP-08 | 官方 py-fsrs 适配；L4/l2_fallback；committed Evidence 门禁 |
| T-P3 / T-M1 | TP-09 | 标准 4 参数 BKT（`bkt:v1`）+ 不可变 Snapshot；TaskCompleted 无证据不变；共用 `resolve_attachment_grain` |
| T-M1 | TP-10 | `mastery-blend:v1` 读模型；公式版本入 Snapshot；L2 上卷只读；契约 `display_mastery` / `observation_count` |
| T-P1 / T-SCP1 | TP-11 | Goal 状态机；`enabled_subjects` 门禁；Achieved 需证据；`mark_at_risk` 接口 |
| T-T1 | TP-12 | TimeProfile + OR-Tools 窗装载；DeclaredSchoolOccupancy 夹具；禁区执法 |
| T-CCPM1 / T-P7 / T-BUF1 / T-SCH1 | TP-13 | 关键链 + 四缓冲 + Plan（Recall 优先、考试 48h）；排程只调 TP-12；事件 PlanGenerated/PlanAdapted |
| T-P3 | TP-14 | LearningTask/Session 状态机；Completed 不写 Mastery；Skip 需确认；Session 时长不驱动 FSRS/BKT；事件严格 EVENT_MODEL Task/Session 目录 |
| T-P7 | TP-15 | Assessment 状态机 + 脚手架证据规则；客观判分/Hybrid；summative→Achieved 联动；FSRS Rating 映射按科学蓝图细化 |
| T-TOC1 | TP-16 | Constraint Engine（`constraint-score:v1`）；确定性 Drum；ConstraintRecalculated；无 LLM 评分路径 |
| T-X1 | TP-17 | Mistake 生命周期；再评门禁 Resolved；Recurring 升级 + 概念诊断计划项；事件 MistakeCreated/Classified/Resolved/Reopened |
| T-X1 / Mistake Engine | TP-22 | PaddleOCR 适配（CI stub；P1 本机实证与 S2-7 运行时回归分开）；低置信 OCR Dispute；变式与 Examiner 同源 Content Engine published；OpenMistake + 错题本 API |
| T-P5 | TP-18 | AI Orchestrator：角色/能力域注册表；schema+KP 校验；审计哈希；提案→commit 唯一路径；架构执法禁 AI 写内核 |
| T-P5 | TP-19 | Teacher 文本/图片教学 + Examiner 题库优先/草案停放；讲解不升掌握；陪伴页 FastAPI 接线 |
| T-SS1 / Content Engine | TP-21 | 统一流水线 + 指纹去重 + QA 门 + 空闲窗调度 + 站点源注册表 + crawl_policy；Internet `[P1 构建]`（Amendment 003） |
| T-SS1 / Content Engine | TP-26 | 采集控制台：进度聚合 Query + 站点发现（确认前不入注册表）+ 运行时 httpx fetcher + 前端控制台 |
| T-SS1 / Content Engine | TP-27 | 进程内 asyncio 调度环（窗外不抓）；DuckDuckGo HTML search（CI stub）；crawl_fetch_log.content_item_id 回填落库；控制台粘贴入库 + policy 只读跳转设置中心 |
| T-SS1 / Content Engine | TP-30 | 控制台「立即采集一轮」：跳过空闲窗手动 run_once；仅守 crawl_policy 节流（无 robots/ToS 前置门槛）；fetch_log.trigger_source=manual；自动环窗外零抓取不回归 |
| T-SS1 / Content Engine | TP-33 | Bing HTML 搜索默认源（国内可达）；发现/抓取网络异常结构化 Command 错误（禁 500）；调度状态区可见 |
| T-SS1 / Content Engine | TP-34 | browser-use 智能采集：ModelProfile；IngestContentPaste 同构；未经 Review 不可选题；CI mock 零浏览器；ChatOpenAI `dont_force_structured_output`（上游拒 json_schema response_format） |
| T-EMO1 | TP-24 | EmotionState 五维 + 衰减；无行为证据 AI 提案不落库；anxiety 超阈 Planning 降载；深度情感仅架构占位 |
| T-GM1 / T-EMO1 | TP-20 | Twin/今日/地图 mock→API；摘除 TP-16/TP-11 pending；CCPM Next Action；红缓冲不推无关新课；作答/错题/会话→emotion 规则自动对账；无积分徽章签到 |
| T-SCH1 / School Context | TP-23 | exam_schedule + homework_item + CaptureMistakePhoto 上传→OCR；Planning 学校优先（48h）；学校页 mock→API；官方课表同步仅占位 |
| T-SCH1 / School Context | TP-29 | school_priority 单内核补全作业优先：HomeworkItem→HOMEWORK occupancy；到期/将到期压制 ChainLearn；Next Action 作业胜；考试 48h 不回归 |
| T-P5 / T-SS1 / T-SCH1 / T-SCP1 | TP-28 | 设置中心：AppSettingsQuery；ModelRouter 配置化；crawl_policy/空闲窗唯一编辑入口；student_profile 启用配置；规划参数 exam/homework horizon 配置化（默认 48h/24h） |
| T-P5 | TP-31 | 真实 LLM Provider：openai_compatible 适配；complete/拨测非 stub 路径；失败显式报错；CI MockTransport 零外网；设置页路由分组与能力域新增；hydrate overlay（不清种子）；persist 失败显式报错；PG 测试临时库隔离；设置页角色/能力域中文标签（labels.ts） |
| T-P5 | TP-32 | 设置中心左侧菜单；ModelProfile 档案 CRUD；UpdateModelRoute→profile_ref；路由解析经档案；连接测试就近反馈；0004 迁移既有 route→同名档案；保存复用 key_ref 无孤儿；删除档案拒有引用 |
| T-P5 | TP-35 | 设置中心五面板全量中文化：SETTINGS_FIELD_ZH 单一事实源；角色/能力域复用 AI_ROLE_ZH/AI_CAPABILITY_ZH；仅显示层，contracts/API/DB 枚举值不动 |
| T-P5 / T-SCP1 | TP-36 | 学生档案枚举锁定：StudentProfileOptionsQuery；UpdateStudentProfile domain 硬校验；设置页下拉/多选；非法中文值拒落库 |
| T-P5 / T-D1 / DATABASE_SCHEMA §1 | TP-37 | 启动 bootstrap：Postgres 事件全量 replay 重建 runtime 投影；五类设置 DB 水合；CORS `AILOS_CORS_ORIGINS` 白名单 |
| T-P5 | TP-38 | Collecting 能力域入 AI 路由页；智能采集先走 Collecting 档案绑定，未配置回退 flash 优选 |
| T-P5 / T-D1 | TP-39 | PG 测试防毁库守卫：DROP/TRUNCATE 仅 ailos_test_*；domain 临时库隔离；开发库 canary 存活对账 |
| DATABASE_SCHEMA / T-D1 / T-M1 | TP-25 | 顺序 SQL + `schema_migrations`；Postgres `learning_event` 追加日志 + §11 投影；`variant_question_id`/`ocr_confidence`；无 `mastery_percent`；持久 store 黄金向量重放；emotion 仅规则写 |
| A1 / A4 / T-P1 / T-SCH1 / T-SS1 | TP-40 | P1 SSOT 与试用基线收口：配置启用、学校优先、无 robots 前置门槛、INDEX/TRACEABILITY 现状一致 |
| T-P1 / T-P3 / T-P4 / T-P6 / T-D1 / T-X1 / T-SCH1 / T-L4 | TP-41 | 单学生真实 Goal→作答→committed Evidence→L4 Mastery/FSRS→Constraint 重算→PlanAdapted 或 no-adaptation 审计；学生主路径去 golden/_MASTERY_FIXTURE；API 不可达 fail closed；重启 Query 一致（`test_tp41_learning_loop.py`） |
| T-SS1 / T-L4 / T-SCP1 / T-X1 | TP-42 | ALG 关键链 `alg_chain_draft_bank` 经现行 QA 门一次性 CLI 发布（`python -m ailos_domain.content.publish_p1_pack`）；每 L4 ≥6 客观+≥2 骨架；Selector 全 K 抽样；启动不自动发布；`docs/P1_PUBLISHED_COVERAGE.md` |
| OD-DEPLOY / T-D1 / T-W1 | TP-43 | P1 手工试用：`ops/` systemd/nginx（API 仅 127.0.0.1 + HTTPS 反代）；备份/恢复带时间戳与 SHA256；独立 `ailos_test_*` 对账 event/evidence/mistake/uploads；回滚不删事件；密钥不进库；缺 VPS 先交本地交付物 |
| T-SS1 / T-L4 / T-P1 / T-P3 / T-D1 / OD-DEPLOY | TP-44 | 发布候选纠偏：CLI 新进程幂等；ContentPublished 保留 explanation；AssessmentStarted 题目快照；因果链 Evidence→Mastery→Constraint→Plan/no-adapt→NextActionIssued；`last_feedback` 自 NextActionIssued 投影；restore 先验库名；backup umask 077；f0cdc887 暂停发布等待复验 |
| T-P1 / T-P5 / T-D1 / OD-DEPLOY / A1 | TP-45 | P1 发布候选最终收口：保留 127.0.0.1 CORS 与设置页重试；禁止启动自动写入 `student_a_profile`；显式幂等 `python -m ailos_api.init_p1_student`；无档案 fail-closed；生产 restore 文档含 `--expected-database` |
