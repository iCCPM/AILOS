# Task Packages（Phase 0.6 修订）

**Status:** Phase 1 施工中（包定义权威）  
**取代细节：** [PHASE0_COMPLETION_REPORT.md](./PHASE0_COMPLETION_REPORT.md) §6 的 TP 正文（该节标 SUPERSEDED，包号保留）。  
试用基线：[P1_TRIAL_BASELINE.md](./P1_TRIAL_BASELINE.md)。

工时为单人文档+实现粗估（小时）。文件数为预期新增/大改源文件，不含测试夹具细目。

---

## 修订后的 TP-00B–00E、TP-01–20

推荐顺序：TP-01 → **TP-00B** → **TP-00C** → **TP-00D** → **TP-00E** → 其后按各包 Dep。后端实现 Command/Query 时以契约为准，并把对应 mock 换成真实 API。

### TP-01 单体仓库与工程骨架 `[P1 构建]`

- **Objective：** `apps/api` `apps/web` `packages/domain` + CI。
- **Rules：** 无积分模块。
- **Dep：** OD-STACK。
- **Modules：** repo、CI。
- **交付物：** 仓库骨架、CI 配置、边界 README。
- **预估：** ~8 文件，8h。
- **AC：** CI 绿灯；目录符合边界。
- **Tests：** CI。
- **Trace：** T-W1。

### TP-00B 前端契约与 Mock 原型 `[P1 构建]`

- **Objective：** `apps/web` 五个核心页面可运行、可点击；数据全部来自 mock JSON，**不调真后端**。页面：
  1. 今日视图（Next Action）
  2. 知识地图（L1–L4）
  3. 错题本
  4. Twin 面板（Drum / 缓冲 / 情绪五维）
  5. 陪伴对话
- **Rules：**
  1. mock 字段名必须与 [AILOS_DATABASE_SCHEMA.md](./AILOS_DATABASE_SCHEMA.md) **逐字一致**，禁止发明字段。
  2. Command/Query 的 TypeScript 类型单独成包（建议 `packages/contracts`）；后续后端 TP 以此契约为准对接。
  3. 禁止积分、徽章、签到；视觉与文案遵守「温和陪伴、不强迫」。
  4. 中文字体渲染正常；面向初中生；信息密度适中。
  5. 每个页面标注数据来源：`mock` / 待对接 TP 编号（见下表）。
- **Dep：** TP-01。
- **Modules：** `apps/web`、`packages/contracts`。
- **交付物：** 五页原型、mock JSON、契约类型包、页内来源标注。
- **预估：** ~16 文件，24h。
- **AC：** 五页面可运行可点击；mock 与 schema 字段一致；无游戏化元素。
- **Tests：** 契约类型与 mock 键名对照 schema 的静态检查（可用测试列出必填字段）。
- **Trace：** T-W1, T-GM1。

页面 → 待对接 TP（页内必须写出）：

| 页面 | 待对接 |
|---|---|
| 今日视图 | （TP-20 已接线 HTTP；pending 清空） |
| 知识地图 | （TP-11/TP-20 已落地；图谱/mastery/anxiety 已接线；pending 清空） |
| 错题本 | （TP-17/TP-22/TP-23 已落地；Mistake OCR/变式同源 + CaptureMistakePhoto 拍照录入；pending 清空） |
| Twin 面板 | （TP-10/TP-16/TP-20 已落地；情绪 TP-24 + Twin HTTP 已接线；pending 清空） |
| 陪伴对话 | （TP-18/TP-19 已接线 HTTP；pending 清空） |
| 采集控制台 | （TP-26 已接线 HTTP；pending 清空） |
| 学校日程 | （TP-23 已接线 HTTP：校历/考试/作业拍照 + Planning 学校优先；官方课表同步仅占位；pending 清空） |

**`pending_tps` / 待对接语义（权威）：**

1. **含义 =「对应领域模型尚未落地」**，不是「HTTP 未接通」。某 TP 的领域模型与契约字段落地后，mock 由 schema/静态测试绑定真实模型形状，即可从该页 `pending_tps` 摘除该编号；页上 `mode: "mock"` 可仍保留。
2. **mock → 真实 HTTP 接线归属（缺口上报）：** TP-06–25 **没有**单独的「HTTP 路由 / 传输层」任务包。TP-06 只交付应用层 Command/Query 边界与架构测试，**不**负责把 Web mock 换成 HTTP 调用。现行口径见本节开篇与 `AGENTS.md` §8.5：各业务后端 TP 落地其 Command/Query 时，同步替换对应 mock 为真实 API。`apps/api` HTTP 路由骨架仍为占位。若需集中传输层包，须人工裁决修订本文件；**禁止 Agent 自行发明新 TP 号**。
3. **接线裁决（已批准，不单开 TP）：** 首个落地 Command/Query 且有页面消费的业务后端 TP，在同一 TP 内附带交付：**(a)** `apps/api` 最小 FastAPI app + 该切片路由（约 2–3 文件）；**(b)** 对应页面切片 mock→真实 API 替换（对照 `AGENTS.md` §8.5 与 `packages/contracts` 字段，禁止另起字段名）；**(c)** 闸口报验中说明本次接线范围。其余 TP 维持 mock + schema 测试绑定真实模型。TP-06 本身不触发本条。
4. **接线裁决第 3 条不由 TP-10 触发：** TP-10 未在 `apps/api` 落地应用层 Query；mock→真实 HTTP 接线随 TP-16 Twin 面板或首个写路径业务 TP 集中落地。

### TP-00C 目标画像 Mock `[P1 构建]`

- **Objective：** Twin 增加目标画像卡；知识地图 L4 复用 Bloom 绿阶；contracts 含 Goal 画像字段。
- **Rules：**
  1. 覆盖式已点亮/未点亮；区间与周趋势；学生视图禁止分数缺口数字。
  2. 色阶按 L4【已验证最高 Bloom】单色相绿阶（灰→墨绿）；禁止用红表示掌握不足。
  3. 板块全绿 = 达到 `subject_target_profiles` 目标层级，非绝对最高层。
  4. anxiety 超阈时卡片弱化为「本周前进方向」。
  5. 禁止积分徽章签到；页内标注待对接 TP-05、TP-10、TP-11、TP-20。
- **Dep：** TP-00B。
- **Modules：** `apps/web`、`packages/contracts`。
- **交付物：** 目标画像 mock、Bloom 色阶组件、契约类型、Twin/地图页更新。
- **预估：** ~8 文件，8h。
- **AC：** Twin 可见深圳中学 + ALG-QUAD 马赛克；地图 L4 同色阶；无分数差距数字；无游戏化。
- **Tests：** 契约 Bloom 枚举 + mock 画像字段静态检查。
- **Trace：** T-P1, T-GM1, PRODUCT_MODEL §7b。

### TP-00D 目标画像全景层 Mock `[P1 构建]`

- **Objective：** Twin 目标画像升级为全景层（数学 6×L1 及全部 L2）+ ALG-QUAD 钻取层。
- **Rules：**
  1. L1/L2 ID 与名称以 [SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md](./SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md) §1–§2 为权威，禁止编造。
  2. 无 L4 的板块灰态「L4 待展开」；展开板块显示「已达标 x/y」。
  3. 色阶沿用 PRODUCT_MODEL §7b；禁止红色表掌握不足；anxiety 弱化保持。
  4. 文案注明其他学科随 `enabled_subjects` 启用后出现。
  5. 页内标注待对接 TP-04、TP-05、TP-10、TP-11、TP-20。
- **Dep：** TP-00C。
- **Modules：** `apps/web`、`packages/contracts`。
- **交付物：** panorama mock、两层 Twin 卡、契约字段。
- **预估：** ~6 文件，6h。
- **AC：** 6 个 L1、53 个 L2 全覆盖；仅 ALG-QUAD 可钻取 L4；无编造节点；无分数缺口。
- **Tests：** panorama L1/L2 计数与权威清单对照。
- **Trace：** T-P1, T-G1, PRODUCT_MODEL §7b。

### TP-00E 试用反馈修订包 `[P1 构建]`

- **Objective：** 学生视图全站中文化 + Redmancy 品牌；今日进度/每日一句/周小结；拍照与语音占位；文档固化显示原则。
- **Rules：** 见 PRODUCT_MODEL §7a；禁止积分徽章签到；色阶无红表掌握不足；分数目标仅存家长配置 mock。
- **Dep：** TP-00D。
- **Modules：** `apps/web`、`packages/contracts`、PRODUCT/DOMAIN/KG/GLOSSARY。
- **交付物：** 中文标签层、今日扩展 mock、陪伴文案重写、文档补丁。
- **预估：** ~12 文件，10h。
- **AC：** 学生主文案无英文术语/节点 ID；陪伴无元话术；进度条声明非掌握度；品牌 Redmancy。
- **Tests：** today_extras + companion 文案静态检查；家长分数字段存在但不进学生渲染断言。
- **Trace：** T-GM1, PRODUCT_MODEL §7a。

### TP-02 Identity 与 Student 聚合 `[P1 构建]`

- **Objective：** Account ≠ Student；profile 含 `enabled_subjects` / `target_exam`。
- **Rules：** 注册不写掌握。
- **Dep：** TP-01。
- **交付物：** Student 聚合、学生 A 配置（sz_junior_math + 中考）、学生 B 空科目占位。
- **预估：** ~6 文件，10h。
- **AC：** A 启用数学；B 无启用学科不能激活数学外 Goal。
- **Tests：** 配置隔离。
- **Trace：** C-USER-VS-TWIN, A1。

### TP-03 事件日志与重放 `[P1 构建]`

- **Objective：** 统一信封、追加、重放。
- **Dep：** TP-01。
- **交付物：** event store、replay。
- **预估：** ~8 文件，16h。
- **AC：** 重放两次一致。
- **Tests：** 幂等。
- **Trace：** T-D1。

### TP-04 知识图谱 L1/L2 + 7 边 `[P1 构建]`

- **Objective：** 发布 sz_junior_math L1/L2；领域支持多 Subject。
- **Rules：** 树不是唯一结构；Phase 1 **仅启用**数学包。
- **Dep：** TP-01。
- **交付物：** 节点/边 API、夹具图、ALG-QUAD L3/L4 范例数据。
- **预估：** ~12 文件，24h。
- **AC：** 前置闭包；非启用学科节点可存不可对学生 A 派发。
- **Tests：** 图夹具 + 配置过滤。
- **Trace：** T-G1, T-SCP1（修订为启用过滤）。

### TP-05 能力模型与 KP×Skill 矩阵 `[P1 构建]`

- **Objective：** Bloom 与知识点矩阵，不是树。
- **Dep：** TP-04。
- **交付物：** skill、knowledge_point_skill。
- **预估：** ~5 文件，8h。
- **AC：** 同一 L4 Recall≠Apply 独立。
- **Tests：** 矩阵约束。
- **Trace：** T-C1。

### TP-06 Command/Query 边界 `[P1 构建]`

- **Objective：** Web 只能经应用层发 Command / Query；无直接 Domain 暴露。
- **Rules：** T-W1；禁止 UI import `packages/domain` 内部；本包不实现后续业务 Command 写入逻辑。
- **Dep：** TP-01–03。
- **交付物：** 应用层、架构测试。
- **预估：** ~6 文件，10h。
- **AC：** UI 不能 import domain 内部；架构测试在违规 import 时必须真实失败。
- **Tests：** import 边界。
- **Trace：** T-W1。

### TP-07 Evidence 管道 `[P1 构建]`

- **Dep：** TP-03。
- **交付物：** evidence 状态机、权重表。
- **预估：** ~8 文件，16h。
- **AC：** 无 commit 不碰 Mastery。
- **Trace：** T-P4。

### TP-08 FSRS `[P1 构建]`

- **Dep：** TP-07。
- **交付物：** 官方库适配，挂 L4。
- **预估：** ~5 文件，12h。
- **AC：** 官方样例。
- **Trace：** T-F1。

### TP-09 BKT + Snapshot `[P1 构建]`

- **Dep：** TP-07。
- **交付物：** BKT 更新、不可变快照，挂 L4。
- **预估：** ~8 文件，16h。
- **AC：** TaskCompleted 无证据不变。
- **Trace：** T-P3, T-M1。

### TP-10 Mastery 读模型 `[P1 构建]`

- **Dep：** TP-08, TP-09。
- **交付物：** blend 版本、L2 上卷视图。
- **预估：** ~4 文件，8h。
- **AC：** 公式版本入快照。
- **Trace：** T-M1。

### TP-11 Goal 状态机 `[P1 构建]`

- **Dep：** TP-04, TP-09。
- **交付物：** Goal/Objective；校验 enabled_subjects。
- **预估：** ~6 文件，12h。
- **AC：** 任务全完成≠Achieved；未启用学科 Goal 拒绝。
- **Trace：** T-P1。

### TP-12 TimeProfile + OR-Tools `[P1 构建]`

- **Dep：** TP-02, TP-23（学校槽可后接，先用声明窗）。
- **交付物：** 时间窗、冲突检测。
- **预估：** ~8 文件，16h。
- **AC：** 重叠失败。
- **Trace：** T-T1。

### TP-13 CCPM Planning + Recall `[P1 构建]`

- **Objective：** 关键链+缓冲+学校约束；OR-Tools 只排程。
- **Dep：** TP-08, TP-11, TP-12, TP-04。
- **交付物：** chain、buffer、plan。
- **预估：** ~14 文件，32h。
- **AC：** 无链计划非法；学校考试 48h 优先。
- **Trace：** T-CCPM1, T-P7。

### TP-14 Task / Session `[P1 构建]`

- **Dep：** TP-13, TP-03。
- **交付物：** 任务状态机。
- **预估：** ~6 文件，10h。
- **AC：** Completed 不写掌握。
- **Trace：** T-P3。

### TP-15 Assessment `[P1 构建]`

- **Dep：** TP-05, TP-07。
- **交付物：** 评估状态机、客观判分。
- **预估：** ~8 文件，16h。
- **AC：** 有提示 → ScaffoldedCorrect。
- **Trace：** 科学蓝图。

### TP-16 诊断 / 约束识别 `[P1 构建]`

- **Objective：** Drum + gap；AI 只解释。
- **Dep：** TP-04, TP-10。
- **交付物：** Constraint Engine 最小版。
- **预估：** ~8 文件，16h。
- **AC：** 黄金 Twin → 固定 Drum。
- **Trace：** T-TOC1。

### TP-17 Mistake 状态机（实体闭环） `[P1 构建]`

- **Objective：** DOMAIN §2.11 生命周期；细节见 Mistake Engine。
- **Dep：** TP-15, TP-04。
- **交付物：** Mistake 聚合、未再评不 Resolved。
- **预估：** ~8 文件，16h。
- **AC：** 仅收藏 ≠ Resolved。
- **Trace：** T-X1。
- **注：** OCR 全链路见 TP-22。

### TP-18 AI Orchestrator `[P1 构建]`

- **Dep：** TP-06, TP-07。
- **交付物：** 角色+能力域声明、schema 校验、审计哈希。
- **预估：** ~10 文件，20h。
- **AC：** 虚构知识点拒绝。
- **Trace：** T-P5。

### TP-19 Teacher + Examiner MVP `[P1 构建]`

- **Dep：** TP-18, TP-15, TP-14。
- **交付物：** 文本+图片教学、出题草案。
- **预估：** ~10 文件，20h。
- **AC：** 讲解不升掌握。
- **Trace：** T-P5。

### TP-20 Twin UX + Next Action `[P1 构建]`

- **Dep：** TP-10, TP-13, TP-16, TP-24。
- **交付物：** Drum/证据/情绪最小展示；无积分。
- **交付物增补（TP-24 未纳入项收口，owner 2026-08-16 裁决）：**
  1. Twin 面板 / 知识地图 mock→真实 API 收尾：摘除 TP-16、TP-11 对应 `pending_tps`（按 TP-00B 待对接语义逐项核）。
  2. 行为事件→情绪规则自动触发：作答 / 错题 / 会话事件的上游调用方接入 `ApplyEmotionBehavior`，不再依赖手工 Command。
- **预估：** ~14 文件，28h。
- **AC：** 无 points/badge/checkin；红缓冲不推无关新课；作答事件后 emotion_state 经规则服务自动更新（有对账测试）。
- **Trace：** T-GM1。

---

## 新增 TP

### TP-21 Content Engine 采集管线 `[P1 构建]`

- **Objective：** Ingestion→…→Selection；Official + Student 先行；Internet 空闲时段自动采集（站点源注册表 + 调度爬取，粘贴入口兜底）。
- **Dep：** TP-04, TP-18。
- **交付物：** content_item 流水线、指纹去重、QA 门、采集调度器（空闲时段窗口 + crawl_policy 配置）、站点源注册表。
- **预估：** ~20 文件，40h。
- **AC：** 未 Review 不可选题；调度器仅在配置的空闲窗口内运行；增量重复抓取不产生新 Item（指纹去重命中）；站点源可增删。
- **Trace：** Content Engine。

### TP-22 Mistake OCR 闭环 `[P1 构建]`

- **Objective：** PaddleOCR + 分类学 + 变式 + FSRS 复测阈值。
- **Dep：** TP-17, TP-08, TP-21。
- **交付物：** OCR 适配、根因协议、Resolved 规则。
- **交付物增补（TP-21 未纳入项收口，owner 2026-08-16 裁决）：** 题库读模型合流——Examiner 选题与变式选题统一走 Content Engine 的 Question 投影（`published` 唯一可选源），废除 Examiner 侧独立的 PublishedQuestionBank 读模型。
- **预估：** ~14 文件，28h。
- **AC：** 低置信不 commit；无间隔复测不 Resolved；Examiner 与变式选题同源（有同源测试）。
- **Trace：** T-X1, Mistake Engine。
- **未纳入项收口（TP-22 报验 2026-08-16，owner 裁决）：**
  1. 拍照录入端到端上传流（`CaptureMistakePhoto` Command + 图片上传管线）→ 并入 TP-23，见 TP-23 交付物增补。
  2. `variant_question_id` / `ocr_confidence` 持久化列 → TP-25 迁移对齐（维持原报验口径；TP-25 指令已含「§7 Mistake 增列」要求）。
  3. 真实 PaddleOCR 运行时回归 → **拆开表述（TP-40）：** CI 仍强制 StubOcrTool；P1 本机允许 `AILOS_OCR=paddle`（owner 2026-08-18 实证，commit `eb93a39`）。S2-7 是可重复运行时回归套件，不是「P1 无真机 OCR」。

### TP-23 School Context `[P1 构建]`

- **Objective：** 日历 + 考试日程 + 作业拍照入口；学校优先。
- **Dep：** TP-02, TP-12, TP-21, TP-22（因下方增补引入，拍照管线落地后接 TP-22 OCR 适配）。
- **交付物：** exam_schedule、homework_item、Planning 优先级。
- **交付物增补（TP-22 未纳入项收口，owner 2026-08-16 裁决）：** 拍照入口泛化为作业 + 错题共用管线——新增 `CaptureMistakePhoto` Command 与图片上传管线（contracts 先行，api 落地，web 错题本页「拍照录入」按钮由 UI 占位转为真实入口），上传成功后的图片引用须能进入 TP-22 的 OCR 适配入口（CI 仍强制 Stub OCR）。
- **预估：** ~10 文件，20h。
- **AC：** 考试 48h 内系统新课让路。
- **Trace：** School Context。
- **占位：** 官方课表同步 `[仅架构占位]`。

### TP-24 EmotionState 最小版 `[P1 构建]`

- **Objective：** 五维 + 行为规则写入；AI 只提议。
- **Dep：** TP-03, TP-14。
- **交付物：** emotion_state、衰减、Planning 降载阈值。
- **预估：** ~6 文件，12h。
- **AC：** 无行为事件时 AI 提案不落库；anxiety 超阈降载。
- **Trace：** Twin v2 Emotion。
- **占位：** 深度情感计算 `[仅架构占位，Phase 2+]`。

### TP-25 Database Schema 迁移 `[P1 构建]`

- **Objective：** 按 DATABASE_SCHEMA 落地表与索引，对齐 BKT/FSRS 列。
- **Dep：** TP-01；与 TP-03/07/09 并行需契约先冻结。
- **owner 裁决（2026-08-16，OD-DEPLOY）：** 引擎维持 Postgres（OD-GRAPH-DB 原案，VPS 部署形态）；psycopg 驱动依赖已批准，免 §5.4 停止条件；迁移用顺序 SQL 文件 + 版本表，不引 alembic。
- **交付物：** migration、无 mastery_percent。
- **预估：** ~10 文件，16h。
- **AC：** schema 测试；重放列齐全。
- **Trace：** DATABASE_SCHEMA。

### TP-26 Content 采集控制台 `[P1 构建]`（owner 2026-08-16 裁决新增）

- **Objective：** 采集模块前端控制台：站点源管理（添加/删除 URL）、站点自动发现、采集计划视图、采集进度可视化。
- **Dep：** TP-21。
- **交付物：**
  1. contracts：`ContentProgressQuery`（站点数、按状态/题型/学科聚合的 Item 计数、近 N 次抓取日志摘要）、`DiscoverSiteSources` Command + 发现结果 Query（可插拔 search provider，CI 用 stub）；修订 queries.ts 中"无前端页"注释。
  2. api：进度聚合 Query + 发现端点（复用 TP-21 content runtime）。
  3. **真实外网 fetcher（TP-21 未纳入项收口）：** httpx + 正文抽取实现，运行时默认启用、CI 仍用 StubFetcher/录制夹具；遵守 `crawl_policy` 并发/间隔参数。
  4. web：采集控制台页——站点源增删表单、发现候选确认列表、空闲窗/`crawl_policy` 计划视图、进度可视化（按状态/题型的分布条、抓取时间线），视觉沿用现有墨绿单色相语言，禁游戏化元素（铁律 1）。
- **预估：** ~14 文件，28h。
- **AC：** 页面可添加/删除站点源并真实落 API（`mode: "api"`，API 不可达时本地草稿兜底）；进度数字与 `crawl_fetch_log`/`content_item` 聚合一致（有对账测试）；发现候选不确认不入注册表。
- **Trace：** Content Engine（T-SS1）。

### TP-27 采集运行化 `[P1 构建]`（owner 2026-08-16 裁决新增，TP-26 未纳入项收口）

- **Objective：** 采集模块从"能力齐备"推到"日常自转"。
- **Dep：** TP-26。
- **交付物：**
  1. 后台定时爬取：Windows 计划任务或 API 进程内 asyncio 调度环，到空闲窗自动调用既有 `run_once`；启停与最近一次运行状态在控制台可见。
  2. 真实外网 search provider：家庭自用免 key 方案优先（如 DuckDuckGo/Bing HTML 端点），可插拔接口沿用 TP-26；CI 仍 stub。
  3. 控制台 `crawl_policy` 区**只读展示 + 跳转设置中心**（编辑表单移交 TP-28，策略编辑单一入口）。
  4. `crawl_fetch_log.content_item_id` ingest 后回填。
  5. 控制台粘贴入库入口（接既有 `IngestContentPaste`）。
- **预估：** ~7 文件，14h。
- **AC：** 调度环在窗口外不发起抓取（对账测试）；真实 provider 输出结构与 stub 契约一致（契约测试）；回填后日志可追溯到 Item。
- **Trace：** Content Engine（T-SS1）。

### TP-28 设置中心 `[P1 构建]`（owner 2026-08-16 裁决新增）

- **Objective：** 全局设置页，统一管理 AI 模型路由、采集策略、学生档案启用配置。
- **Dep：** TP-18, TP-26, TP-29（规划参数增补引入）。
- **交付物：**
  1. contracts：`AppSettingsQuery`、`UpdateModelRoute` / `UpdateStudentProfile` Command（`UpdateCrawlPolicy` 复用 TP-21 已有）。
  2. 模型路由配置化：Model Router 读配置表（角色 × 能力域 → provider/model/endpoint/key 引用）；**配置是基础设施不是领域状态**——不写领域事件、不进 Evidence；API key 本地存储、脱敏显示、禁入日志与审计哈希原文。
  3. api：settings runtime + HTTP 切片。
  4. web：设置中心页三分区——AI 模型路由（含连接测试）、采集策略（`crawl_policy` + 空闲窗 + fetcher 模式，自 TP-27 移交的唯一编辑入口）、学生档案（`enabled_subjects` / `target_exam` / 时间预算）。
- **交付物增补（owner 2026-08-16 裁决——规划参数配置化）：** 规划/学校策略参数从代码常量迁移到配置表，设置中心新增「规划策略」区可编辑，首期至少含：`EXAM_PRIORITY_HORIZON`（现 48h，TP-13 内核）、`HOMEWORK_DUE_HORIZON`（现 24h，TP-29 内核）。`school_priority` 等内核改为读配置、带默认值兜底；仍遵守"配置是基础设施不是领域状态"——参数变更不写领域事件、不进 Evidence，改后下一次 Planning 生效。后续新增同类设计参数一律进配置，禁止再硬编码常量。
- **Rules：** CI 全 stub，设置变更不触发真实 LLM 调用；启用配置仍只经 `student_profile`（Amendment 002 A1），禁止新造学科门控。
- **预估：** ~12 文件，24h。
- **AC：** 改模型路由后下一次 AI 调用走新配置（router 配置测试）；key 不出现在事件/日志（静态扫描测试）；采集策略编辑单一入口（控制台只读断言）；规划参数（考试 48h / 作业 24h 窗口）改值后下一次 Planning 生效且内核无残留硬编码常量（配置读取测试）。
- **Trace：** T-P5, T-SS1。

### TP-29 作业优先内核补全 `[P1 构建]`（owner 2026-08-16 裁决，TP-23 卡点上报收口，选 A）

- **Objective：** SCHOOL_CONTEXT §3 第 2 条与 §6「作业到期与系统任务冲突 → 作业胜」在既有 `school_priority` 单内核中落地（铁律 #4：学校是主系统）。
- **Dep：** TP-23。
- **交付物：**
  1. `planning/school_priority.py` 扩展：消费 HomeworkQueue / 作业占用，到期/将到期校内作业压制系统任务；优先级序维持单一口径 "1.exam_48h 2.homework 3.forgetting_red 4.drum 5.chain"。
  2. 作业数据来源为 TP-23 `homework_item` 实体的真实读路径；**禁止新建平行优先级模块或第二套作业判定**。
  3. 测试：§6「作业到期与系统任务冲突 → 作业胜」专项测试；既有考试 48h 测试保持绿。
  4. 同轮更新：SCHOOL_CONTEXT（标注作业条款已接通）+ TRACEABILITY。
- **预估：** ~3 文件，6h。
- **AC：** 作业到期与系统任务冲突时 Next Action 作业胜（有测试）；考试 48h 行为不回归；全库无第二个作业优先级判定路径。
- **Trace：** School Context。

### TP-30 手动触发采集 `[P1 构建]`（owner 2026-08-17 裁决新增——控制台加手动运行入口）

- **Objective：** 采集控制台提供「立即采集一轮」手动按钮，operator 不等空闲窗即可触发。
- **Dep：** TP-27。
- **交付物：**
  1. api：手动触发端点，直接调用既有 `run_once`；仍遵守 `crawl_policy`（max_urls_per_run / 间隔）节流，**无 robots/ToS 前置门槛**（Amendment 003）；fetch log 记录触发来源（manual / auto）以便追溯。
  2. web：控制台「立即采集一轮」按钮 + 本轮结果摘要展示（抓取数、新增 Item 数、错误）。
- **边界：** 手动触发是 operator 行为，不影响 TP-27 AC——自动调度环在空闲窗外仍不得发起抓取；禁止借手动入口实现策略编辑（编辑单一入口仍在设置中心）。
- **预估：** ~3 文件，4h。
- **AC：** 点击后立即执行一轮采集且 log 标记 manual（测试）；自动环窗外零抓取行为不回归（既有对账测试保持绿）。
- **Trace：** Content Engine（T-SS1）。

### TP-31 真实 LLM Provider 适配 `[P1 构建]`（owner 2026-08-17 裁决新增——TP-28 连接测试与运行时 stub-only 缺口收口）

- **Objective：** 非 stub provider 的真实调用路径 + 真实连接测试；设置页路由列表可配性补齐。
- **背景：** TP-28 实现了配置管线，但 `ConfigurableModelRouter` 对非 stub provider 仍回退 stub、连接测试硬编码假 ok——Rules 原文"CI 全 stub"被扩大为"运行时也只能 stub"，真实试用时 AI 陪伴/出题全是罐头回复。
- **Dep：** TP-28。
- **交付物：**
  1. OpenAI 兼容 chat completions 适配器（httpx，无新依赖）：`provider=openai_compatible`，endpoint/model 读 `ModelRouteStore`、key 只从 `ApiKeyStore` 取并仅进 Authorization header；超时与错误分类（网络/认证/限流/格式）。
  2. `ConfigurableModelRouter.complete`：非 stub provider 走真实调用；失败**显式报错**，禁止静默回退 stub；AI 失败不得影响领域状态写入（铁律 #2 不变）。
  3. `test_connection`：非 stub provider 发最小真实请求并返回真实延迟/HTTP 状态/错误详情；stub provider 保持现有假应答并标注 `mode:"stub"`。
  4. web 设置页：路由列表可发现性优化（分组/说明文案），允许为同一角色新增能力域路由。
  5. CI 全程零外网：契约测试用本地 mock server 或录制响应；运行时默认仍 stub，显式配置真实 provider 才走网络。
- **交付物增补（owner 2026-08-17 裁决——TP-28 路由持久化三个实证 bug 收口）：**
  1. **hydrate 改 overlay**：`settings_persist.load_model_routes_into` 目前在 DB 有任何行时 `store.routes.clear()` 清掉全部种子路由——改为保留种子、DB 行按 `route_key` 覆盖同名项（实证：用户保存一条路由后，设置页只剩该条）。
  2. **persist 去裸 except**：`settings_persist.py` 所有 `except Exception: return` 静默吞错——改为显式处理：失败写不含敏感信息的错误日志，且写路径失败时 Command 返回错误而非假 ok（实证：用户保存的真实配置未落库，进程内存是唯一副本）。
  3. **测试隔离**：PG 相关测试禁止直写共享开发库——用独立 schema/随机库名或事务回滚；CI 与本地复审不得把测试数据留在 `ailos` 库（实证：`test_tp28_settings.py` 的 `settings-companion-v9` 垃圾行残留开发库并被 hydrate 成"生产"状态）。
- **Rules：** key 不进日志/审计哈希/错误消息原文（静态扫描保持绿）；审计只记 model_id 与 prompt/output 哈希。
- **预估：** ~5 文件，10h。
- **AC：** 非 stub provider 拨测失败返回明确错误（不是假 ok，有测试）；真实 provider 的 complete 输出结构与 stub 契约同构（契约测试）；CI 零外网（无网络调用断言）；key 泄漏扫描绿；hydrate overlay 测试（DB 有 1 行时种子路由仍全量可见）；persist 失败时 Command 显式报错（非静默）；PG 测试隔离（跑完测试套件后开发库 `model_route`/`api_key_store` 无测试残留行，有对账测试或清理脚本证据）。
- **Trace：** T-P5。

### TP-32 设置中心 UX 重构与模型档案 `[P1 构建]`（owner 2026-08-17 裁决新增——三条真实使用反馈收口）

- **Objective：** 设置中心改左侧菜单布局；新增「大模型」档案页（模型配一次，各功能模块下拉选用）；连接测试结果就近反馈。
- **Dep：** TP-31。
- **交付物：**
  1. contracts：`ModelProfile` 实体（profile_id / 显示名 / provider / endpoint / model_id / api_key_ref）；`UpsertModelProfile` / `DeleteModelProfile` Command + 档案列表 Query；`UpdateModelRoute` 改为 role × capability → `profile_ref` 引用（不再逐条填 endpoint/key）。
  2. 迁移 `0004_model_profiles.sql`：`model_profile` 表；`model_route` 增 `profile_ref` 列；迁移脚本内把既有 model_route 行自动转为同名档案并回填引用。
  3. api：档案 CRUD + 连接测试作用于档案；路由解析经档案取 endpoint/model/key（`ApiKeyStore` 机制不变）；保存路由时**复用既有 key_ref 覆盖写**，禁止产生孤儿 key；删除档案前校验无路由引用。
  4. web 设置中心改左侧菜单 + 右侧面板（常规应用设置布局）：菜单项「大模型 / AI 路由 / 采集策略 / 学生档案 / 规划策略」；「大模型」页管档案（增删改 + 连接测试，结果就近显示在按钮旁）；「AI 路由」页每个角色 × 能力域用下拉选择已配档案。
  5. 连接测试/保存等操作反馈一律就近展示在触发按钮旁，禁止页面顶部远离开关的全局通知（本次反馈第 3 条）。
- **Rules：** key 安全红线不变（脱敏、不进日志/审计）；CI 全 stub 零外网；中文显示名仍走 `labels.ts`。
- **预估：** ~8 文件，14h。
- **AC：** 路由改指档案后下一次 AI 调用走档案配置（测试）；既有 model_route 行自动迁移为档案（迁移测试）；保存同一路由两次后 `api_key_store` 行数不增（无孤儿 key 测试）；侧边栏导航 / 下拉选档案 / 测试结果就近（web vitest）。
- **Trace：** T-P5。

### TP-33 国内可用搜索源 + 采集容错 `[P1 构建]`（owner 2026-08-17 裁决新增——真实网络环境实证收口）

- **Objective：** DDG 在中国大陆不可达（实证：`html.duckduckgo.com` SSL 连接被重置），改用国内可达的搜索端点；采集/发现失败不得 500。
- **Dep：** TP-27。
- **交付物：**
  1. `BingHtmlSearchProvider`（默认走 `https://cn.bing.com/search`，实证 200 可达）；可插拔接口不变，运行时默认搜索源改为 Bing，`AILOS_CONTENT_SEARCH=ddg` 仍可选 DDG。
  2. 发现/抓取的网络异常（连接失败、SSL 重置、超时、HTTP 非 200）必须转化为结构化错误返回（Command 结果 `status=error` + 分类 detail），禁止未捕获异常冒泡成 HTTP 500。
  3. 控制台显示最近一次发现/抓取的错误详情（复用调度状态区）。
- **预估：** ~4 文件，6h。
- **AC：** Bing provider 输出与 stub/DDG 契约同构（契约测试）；模拟网络失败时返回结构化错误而非 500（测试）；CI 零外网不变。
- **Trace：** Content Engine（T-SS1）。

### TP-34 browser-use 智能采集适配 `[P1 构建]`（owner 2026-08-17 裁决：采用 browser-use 方案，依赖已批准）

- **Objective：** 解决"抓取成功但抽取零产出"（实证：菁优网 6 页 0 入库）——用 browser-use（LLM + Playwright）代理完成"站点导航 → 题目页定位 → 结构化抽取"。
- **Dep：** TP-33。
- **依赖批准（owner 2026-08-17，§5.4 豁免）：** `browser-use`、`playwright`（含 chromium 二进制，仅运行时安装，CI 不需要）。
- **交付物：**
  1. `BrowserUseExtractionAgent` 适配器：输入站点源，任务提示词为"定位中考数学题列表页并抽取 N 道题（题干/选项/答案/解析/知识点标签候选）为结构化 JSON"；LLM 客户端从既有 `ModelProfile` 档案读取（复用 TP-32，禁止另配 key 入口），默认用 flash 级模型。
  2. 产出接既有 Ingestion 管线（与 `IngestContentPaste` 同构的提议入口）：**LLM 只提议，QA 门 + Review 仍是 `published` 唯一路径**（铁律 #2 不变）；指纹去重照常。
  3. 成本控制：抽取页数受 `crawl_policy.max_urls_per_run` 硬上限；列表页导航与详情页抽取分步计费日志（token 用量入控制台展示，不进事件流）。
  4. 控制台：站点源可加注"使用智能采集"开关；运行结果展示抽取题数与 QA 通过率。
  5. CI 零网络零浏览器：适配器测试全 mock（无 Playwright、无外网）；真实端到端仅在 owner 本机手动验证。
- **Rules：** 反爬现实的预期管理——遇验证码/登录墙的站点允许放弃并记录，禁止绕过付费墙；**无 robots.txt / 站点 ToS 前置门槛**，仅 `crawl_policy` 节流（Amendment 003）。
- **预估：** ~8 文件，20h。
- **AC：** 适配器输出结构与粘贴入库同构（契约测试）；抽取产物未经 Review 不可选题（红线测试）；CI 零网络零浏览器（断言）；owner 本机端到端演示：至少 1 个真实站点抽取出 ≥1 道结构化题进入 QA 门（报验附截图/日志）。
- **Trace：** Content Engine（T-SS1）。

### TP-35 设置中心全量中文化 `[P1 构建]`（owner 2026-08-17 裁决新增——非英文用户可用性）

- **Objective：** 设置中心所有面向用户的英文标识（字段名、枚举值、按钮、状态文案）全部中文化，不懂英文也能完成配置。
- **Dep：** TP-32。
- **交付物：**
  1. web：设置中心五个面板（大模型 / AI 路由 / 采集策略 / 学生档案 / 规划策略）的所有 label、占位符、按钮、状态/错误文案、枚举显示值中文化；技术字段名（如 `max_concurrent`）以"中文名（英文字段）"或纯中文 tooltip 形式呈现，禁止裸英文字段名做 label。
  2. 显示名映射统一进 `labels.ts`（单一事实源），角色/能力域复用既有 `AI_ROLE_ZH` / `AI_CAPABILITY_ZH`。
  3. 仅改显示层：contracts / API / 存储的英文枚举值与字段名一律不动。
- **预估：** ~3 文件，4h。
- **Trace：** T-P5。

### TP-36 档案字段枚举锁定与后端校验 `[P1 构建]`（owner 2026-08-17 裁决——实证：自由文本致非法枚举落库，学科门控静默失效）

- **Objective：** 学生档案枚举字段（启用学科/目标考试/学段/启用内容包）改下拉锁定输入；后端硬校验拒绝非法值。
- **背景实证：** 设置页自由文本导致 `'数学'/'深圳中考'/'深圳初中数学'` 落库，与领域枚举（`Mathematics`/`shenzhen_zhongkao`/`sz_junior_math`）不匹配，`dispatch` 的 enabled_subjects 门控会拒掉一切数学任务；owner 已手工修正存量数据。
- **Dep：** TP-35。
- **交付物：**
  1. contracts：可用选项 Query（学科 / 目标考试 / 学段 / 内容包四组选项，值=英文枚举、显示=中文）。
  2. api：`UpdateStudentProfile` 校验——`enabled_subjects ⊆ Subject`、`target_exam ∈ TargetExam`、`stage ∈ Stage`、`content_packs_enabled ⊆ 已发布内容包`；非法值返回结构化错误（`status=error` + 指明哪个字段哪个值非法），禁止静默落库。
  3. web：四字段改下拉/多选锁定（中文显示，走 `labels.ts`），删除自由文本框。
- **预估：** ~3 文件，4h。
- **AC：** 非法值被后端拒绝（api 测试）；四字段无自由文本输入（web vitest）；存量合法值回显正确。
- **Trace：** T-P5。

### TP-37 启动重放与配置水合 `[P1 构建]`（owner 2026-08-17 裁决——坑排查收口，最高优先）

- **Objective：** API 重启不丢状态——事件重放重建领域投影 + 全部设置从 DB 水合。**这是真实试用的前置硬门槛**（否则女儿每次重启都从零开始）。
- **背景（坑排查实证）：**
  1. `lifespan` 只做迁移 + 爬取环，**无事件重放**：PostgresEventStore 只追加不重放，运行时无任何启动重建/按需读投影路径——重启后错题、掌握度、会话、陪伴历史全部清零。
  2. 配置"只写不读"：`student_profile` / `planning_policy` / `crawl_policy` / `idle_windows` / `site_source` 有 persist 无 load（仅 model_route 有 hydrate）——重启丢全部配置。
  3. CORS `allow_origins=["*"]` + `allow_credentials=True` 为无效组合，VPS 部署隐患。
- **Dep：** TP-25, TP-28。
- **交付物：**
  1. lifespan bootstrap：dsn 存在时从 PostgresEventStore 全量 replay，重建各 runtime 内存投影（mistake / twin / planning / tutor / content / school）；重放确定性——重启前后同一 Query 结果一致。
  2. 设置水合：上述五类配置启动时从 DB 加载（沿用 `load_model_routes_into` 模式），无记录则用默认；水合失败显式日志。
  3. CORS 白名单化：`AILOS_CORS_ORIGINS` env（默认 `http://localhost:5173,http://localhost:5174`），与 credentials 合法组合。
- **预估：** ~6 文件，12h。
- **AC：** 重启一致性测试（写事件 → 重建 runtime → 查询结果一致）；五类设置重启后保持（测试）；非白名单来源 CORS 被拒（测试）；既有全套件不回归。
- **Trace：** T-P5, DATABASE_SCHEMA §1。

### TP-38 采集路由入 AI 路由页 `[P1 构建]`（owner 2026-08-17 裁决新增——采集所用 AI 可视化配置）

- **Objective：** 智能采集的 LLM 选择从代码隐式优选改为 AI 路由页的可见配置项。
- **背景：** TP-34 真机首验实证——`_resolve_llm_config` 的隐式 flash 优选读错数据源，选了 stub；隐藏逻辑不可见不可配是根因之一。
- **Dep：** TP-34。
- **交付物：**
  1. domain：`AICapability` 新增 `Collecting`（采集抽取）枚举值（labels.ts 中文「采集抽取」）。
  2. api：`_resolve_llm_config` 改为**先查路由表**——存在 Collecting 路由绑定则走其档案；未配置才回退 flash 优选（修复后的数据源）；解析路径全程记录所选档案进运行摘要。
  3. web：AI 路由页出现「采集抽取」条目，下拉选档案，与其他模块同一交互。
- **预估：** ~3 文件，4h。
- **AC：** 配置 Collecting 路由后智能采集走所选档案（测试断言 profile_id）；未配置时回退 flash 优选（测试）；AI 路由页可见可配（web vitest）。
- **Trace：** T-P5。

### TP-39 PG 测试防毁库守卫 `[P1 构建]`（owner 2026-08-17 裁决——两次真实配置被清空的根因收口，最高优先）

- **Objective：** 任何测试不得破坏非测试数据库；owner 保存的有效配置在任何测试运行后必须原样存活。
- **背景实证：** `test_postgres_event_store.py`（domain 包）与 `test_tp25/tp27/tp32`（api 包）中的 `DROP SCHEMA IF EXISTS public CASCADE` 直接作用于 DSN 指向的库；domain 包无隔离 conftest，带开发库 DSN 跑测试即整库清档——已两次清空 owner 真实配置（2026-08-17 07:28、09:11 各一次，含 owner 自己的复审触发）。
- **Dep：** TP-31（隔离 conftest 所在）。
- **交付物：**
  1. **毁库守卫**：所有 DROP SCHEMA / DROP DATABASE / TRUNCATE 类测试助手统一收口到一个工具函数，执行前断言目标库名匹配 `ailos_test_*`，不匹配立即 fail fast 并打印目标库名。
  2. **domain 包同等隔离**：`packages/domain/tests/conftest.py` 实现与 apps/api 相同的临时库重定向（`ailos_test_<uuid>`，跑完 drop）。
  3. api conftest 的外科手术式 scrub 改为只在临时库内执行，禁止对开发库 DELETE。
  4. 修正 `test_pg_suite_uses_temp_database_not_shared_ailos` 中硬编码 `/ailos` 后缀的断言，改为从环境推导开发库名。
  5. **配置存活对账测试（终极 AC）**：套件开始时在开发库写入一行仿真配置（非 test 标记的 model_profile），全套件跑完后断言它仍在——任何路径毁了开发库都会红。
- **预估：** ~4 文件，6h。
- **AC：** 上述 1–5 全部有测试/证据；带 `AILOS_DATABASE_URL=.../ailos`（开发库）跑完 domain+api 全套件后，开发库内 owner 数据零损失（对账测试输出为证）。
- **Trace：** T-P5。

### TP-40 P1 SSOT 与试用基线收口 `[P1 构建]`（owner 2026-08-18 裁决新增——诊断先行）

- **Objective：** 消除已知现行文档冲突，锁定 TP-41–43 可施工的唯一口径。
- **Dep：** TP-39。
- **交付物：** INDEX/TRACEABILITY/主环/任务包现状同步；已知冲突按宪法裁决：学科启用只看配置、学校优先级采用 SCHOOL_CONTEXT §3、采集无 robots/ToS 前置门槛；PaddleOCR P1 本机实证与 S2-7 范围分开表述；记录试用候选 commit 与测试基线。
- **预估：** ~6 文件，4h。
- **AC：** 全库检索无“Phase 1 领域禁止非数学 Goal”；Next Action 文档优先级均为“考试→作业→Forgetting/红缓冲→Drum→链”；TP-30/34/TRACEABILITY 无 robots 前置门槛残留；INDEX/TRACEABILITY 不再声称仅五页 mock/Implementation future；不修改冻结内核语义；文档链接检查与全套既有测试绿。
- **Trace：** A1, A4, T-P1, T-SCH1, T-SS1。

### TP-41 单学生真实证据垂直闭环 `[P1 构建]`（owner 2026-08-18 裁决新增——真实试用最高优先）

- **Objective：** 打通真实 Goal→Next Action→作答→Evidence→L4 Mastery/FSRS→重算/改编→新 Next Action；学生主路径不再读 golden/fixture 状态。
- **Dep：** TP-40；复用 TP-03/07–17/20–25/29/37/39；至少 1 个 L4 有 published 题。
- **交付物：**
  1. contracts/api/web：最小 Goal 创建/确认与激活、Next Action 题目呈现、答案提交/结果反馈；禁止 Web import domain。
  2. api 编排只复用既有 TP-11 Goal、TP-15 Assessment、TP-07 Evidence、TP-08/09 FSRS+BKT、TP-13 Planning、TP-17 Mistake；禁止平行状态机/第二套公式。
  3. Twin/Today/Map 读模型改由事件重放后的真实投影生成；移除学生主路径 `golden_twin_input`、`golden_chain`、`_MASTERY_FIXTURE`、固定 Goal。
  4. 作答幂等链：客观题确定性判分→committed Evidence→L4 更新→Constraint 重算→`PlanAdapted` 或显式 no-adaptation 审计；TaskStarted/Completed 本身不写 Mastery。
  5. 错答进入 Mistake；仅独立变式正确 + FSRS 到期复测正确后可 Resolved；测试使用可控时钟，不改生产阈值。
  6. 真实试用核心写路径 API 不可达时 fail closed；禁止“本地草稿已成功”假反馈，非核心只读页可保留明确 mock 标识。
- **预估：** ~18 文件，56h。
- **AC：** 浏览器/API E2E 证明一条关联链 Goal→Attempt→`EvidenceCreated(status=Committed)`→MasteryUpdated→ConstraintRecalculated→PlanAdapted（或现有审计记录明确无需改编）→新 Next Action；提交前 Mastery 不变、重复提交只落一次 Evidence；L4 默认、无 L4 显式 `l2_fallback`；未再评错题不 Resolved；到期学校事项压制系统 New；API 重启前后 Goal/Attempt/Evidence/Mastery/Mistake/Plan Query 一致；核心路径无 fixture/mock；domain/api/web 全套测试绿。
- **Trace：** T-P1, T-P3, T-P4, T-P6, T-P7, T-D1, T-X1, T-SCH1, T-L4。

### TP-42 P1 关键链最小 published 内容包 `[P1 构建]`（owner 2026-08-18 裁决新增——7 天试用供给）

- **Objective：** 把现有 ALG 关键链草案经确定性校验 + QA 门转成可供 TP-41 真实闭环使用的最小 published 包。
- **Dep：** TP-41, TP-21, TP-22；知识图谱/KP×Skill 已发布。
- **范围：** K = 现有 `alg_chain_draft_bank` manifest 中的 L4；已有合格 published 题计入，不扩到全 190 L4。
- **交付物：** published 覆盖矩阵；显式 operator/CLI 一次性发布入口（禁止启动自动发布）；每题答案/解析/能力层/难度/来源；解答骨架；Item Selector 抽样报告。
- **预估：** ~8 文件，24h + 内容审核。
- **AC：** K 中每个 L4 ≥6 道 published 客观题 + ≥2 个解答骨架；所有题走现行流水线/QA 门且有 L4、Bloom、唯一指纹；客观答案由非 LLM 确定性校验或黄金样例复算；draft/ingested/rejected 永不可选；Selector 对 K 全量抽样无空节点、无未启用学科、无重复题冒充变式；不放松 TP-21 QA；全套测试绿。
- **不做：** 全 190 L4、英语/物理、自动发布 AI 草案、继续扩采集通道。
- **Trace：** T-SS1, T-L4, T-SCP1, T-X1。

### TP-43 P1 VPS 手工试用发布与恢复演练 `[P1 构建]`（owner 2026-08-18 裁决新增——非 S2-5 制度化）

- **Objective：** 把通过 TP-41/42 的单学生版本手工部署到 VPS，并证明可访问、可重启、可备份、可恢复、可回滚。
- **Dep：** TP-42, TP-25, TP-37, TP-39；唯一干净发布 commit；owner 提供 VPS/域名权限。
- **交付物：** `ops/` 最小部署/服务/反代模板、环境变量清单、健康检查、Postgres+上传文件备份/恢复脚本、回滚步骤、7 天试用验收表；标准外部前置仅 systemd/nginx/PostgreSQL client，不新增应用运行时依赖。
- **预估：** ~10 文件，16h（不含 DNS 等待）。
- **AC：** 女儿设备经 HTTPS 访问且非公开裸奔；Web/API/Postgres 重启后自动恢复；密钥不进仓库/前端/日志；每日备份带时间戳与校验值；在独立临时库完成一次恢复，事件/Evidence/Mistake/关键 Query 对账一致；可回滚到指定 commit 且不删事件；部署后跑 TP-41 smoke E2E；缺 VPS/域名权限时必须先完成全部本地交付物，再按 AGENTS §6 上报外部卡点。
- **不做：** 多账号、RLS/多学生隔离、完整监控平台、自动弹性、S2-5 运维制度化。
- **Trace：** OD-DEPLOY, T-D1, T-W1。

### TP-44 P1 发布候选真实性与恢复门禁纠偏 `[P1 构建]`（owner 2026-08-19 裁决——f0cdc887 暂停发布）

- **Objective：** 纠偏 TP-42 内容持久化/水合、TP-41 去 fixture/固定链、重启 Query 一致性、TP-43 production restore 门禁与备份权限，使发布候选可复验。
- **Dep：** TP-43。
- **施工安全：** 从 `f0cdc887` 独立 clean worktree + `codex/tp-44-trial-release-fix`；禁止 dirty 复制进 worktree；禁止自动 cherry-pick 回 main；不部署 VPS。
- **交付物：** Postgres 持久化 `ContentPublished`（含 answer/explanation）+ 投影水合；CLI 进程级幂等（新进程覆盖矩阵来自 PG hydrate）；`AssessmentStarted` 不可变题目快照；重启后 `last_feedback` 由 Query 投影从 Evidence/Mastery/Mistake/Constraint/Plan 状态确定性重建（**禁止**把完整 feedback 写入 `MasteryUpdated`）；生产路径无 fixture/强制 `TRIAL_L4`；restore 需 `allow_production` + `expected_database` 与 `current_database()` 精确匹配（先验库再 migrate/truncate）；`backup.sh` umask 077；同轮更新 AGENTS / INDEX / TASK_PACKAGES / TRACEABILITY / P1_TRIAL_BASELINE。
- **预估：** ~20 文件，24h。
- **AC：**
  1. 显式 CLI/`main()`（不得只调内部发布函数）经 `AILOS_DATABASE_URL`/`PostgresEventStore` 持久化 396 条 ContentPublished 与 content_item/question（含 explanation）；API 启动水合；禁止启动自动发布 TP-42 草案；**新进程**第二次 CLI：`published=0`、`skipped_existing=396`，仍输出 K=33、396 指纹与 Selector 正常（覆盖矩阵来自 PG 已发布投影水合，不得按空内存 store 判失败）。
  2. 生产主路径 Student 来自已水合 `student_profile`；启用只看 `enabled_subjects`/`target_exam`；Goal `domain_ids` 决定画像与选题；测试可显式注入，生产不 fallback phase1-fixture；学生 Next Action / Attempt Query 不得泄露 answer/explanation；P1 K 内 published 题 hydrate 后恰好 396 条且逐条 explanation 非空。
  3. 事件因果链：committed `EvidenceCreated` → `MasteryUpdated` → `ConstraintRecalculated` → `PlanAdapted` 或显式 no-adaptation 审计 → `NextActionIssued`（记录 evidence_id/assessment_id/plan_adapted/adaptation_audit/next_action）→ Next Action；`MasteryUpdated` 不得携带 mistake/plan/next_action 等下游 feedback；`plan_blocked` 审计为稳定类型名（如 `no_adaptation:plan_blocked:PlanValidationError`）。四场景重启：提交前 Attempt（含 stem/options/attempt_id）一致可提交；提交后 Goal/Attempt/Evidence/Mastery/Mistake/Plan/`last_feedback` **全字段**一致（含 mistake_id/state/next_action/adaptation_audit，由 replay 后 Query 自 `NextActionIssued` 等投影归并）；重复提交不新增 Evidence；未 Resolved Mistake 仍在。只复用既有事件/状态机。
  4. production restore：除 `allow_production` 外必须提供 `expected_database`，先连接验证与 `SELECT current_database()` 精确匹配，**然后**才允许 `apply_migrations`/truncate；错库名、`postgres` 默认库、缺任一确认 fail-closed 且不得调用迁移；自动化恢复测试仍只能用 `ailos_test_*`；备份含 api_key_store 不可被其他用户读；不执行真实生产恢复。
  5. clean worktree 通过 ruff + pytest domain/api + npm ci/lint/test；PG 测试走 `ailos_test_*`；不删测、不放松门禁；完成报告含 clean commit 计数与 porcelain 空；等待 owner 复验，不部署。
- **不做：** VPS/DNS/TLS、S2 工作、自动合回 main。
- **Trace：** T-SS1, T-L4, T-P1, T-P3, T-D1, OD-DEPLOY。

### TP-45 P1 发布候选最终收口 `[P1 构建]`（owner 2026-08-19 裁决——b536fc5 学生配置纠偏）

- **Objective：** 保留本机 127.0.0.1 CORS 与设置页离线重试；删除生产启动自动写入/注入 `student_a_profile`；改为显式幂等 CLI；无档案 fail-closed；文档发布候选切到 TP-45。不部署。
- **Dep：** TP-44。
- **Rules：**
  1. 保留 b536fc5 的 CORS 默认白名单含 `127.0.0.1:5173/5174`，以及设置页 `Failed to fetch` 说明与「重试」。
  2. `bootstrap.py` / `SettingsRuntime` 生产路径禁止 persist / `setdefault` Student A；测试可 `inject_profile`。
  3. 写入 `student_profile` 只经显式 `python -m ailos_api.init_p1_student`（或测试调用同一函数准备隔离库）；启动无档案必须 fail-closed。
- **交付物：** `ailos_api.init_p1_student` CLI；hydrate fail-closed；禁止自动 seed 测试；`ops/README.md`（发布候选 TP-45、初始化 CLI、生产 restore `--expected-database`）；AGENTS / INDEX / TASK_PACKAGES / TRACEABILITY / P1_TRIAL_BASELINE。
- **预估：** ~8 文件，4h。
- **AC：**
  1. CORS 默认含 `http://127.0.0.1:5173` 与 `:5174`；设置页离线错误可重试。
  2. 启动 hydrate 不 persist `student_a_profile`；无 Student A 行时 raise，表仍为空。
  3. 显式 CLI/`main()` 幂等：首次 `written=1`，第二次 `written=0` 且 `skipped_existing=1`；已有行不覆盖。
  4. ops 发布候选 `git log -1 --grep=^TP-45:`；生产恢复示例含 `--i-understand-production` 与 `--expected-database`。
  5. ruff + pytest domain/api + npm lint/test 绿；不部署。
- **不做：** VPS/DNS/TLS 部署、force push、S2。
- **Trace：** T-P1, T-P5, T-D1, OD-DEPLOY, A1。

---

## 汇总

| 包 | 标签 | 工时估 |
|---|---|---|
| TP-00B | `[P1 构建]` | ~24h |
| TP-00C | `[P1 构建]` | ~8h |
| TP-00D | `[P1 构建]` | ~6h |
| TP-00E | `[P1 构建]` | ~10h |
| TP-01–20 修订 | `[P1 构建]` | ~322h |
| TP-21–39 | 见上 | ~272h |
| TP-40–45 | `[P1 构建]` | ~128h（含内容审核与发布候选收口粗估） |
| 合计粗估 | | ~746h（一人） |

---

## 阶段二候选（owner 2026-08-16 裁决：暂不立项，清单为本节唯一权威）

> 背景：阶段一聚焦 1 名学生（中考方向）在 VPS 上的真实试用（OD-DEPLOY）。
> 以下工作项均为阶段二候选，**未批准前不得开工**；立项时各自转为正式 TP 并补 Dep / AC / 预估。

| # | 候选工作项 | 动因 | 备注 |
|---|---|---|---|
| S2-1 | 多账号认证与会话 | 两个女儿 + 同学家两个孩子，VPS 多用户 | TP-02 是领域聚合非登录系统；schema 已按 student_id 预留 |
| S2-2 | 学生间数据隔离与家长视图边界 | 两个家庭、未成年人数据 | 含 Postgres 权限/行级隔离方案 |
| S2-3 | 小升初方向学科图谱 + 题库 | 小女儿（小升初） | 内容生产，量大于代码；参照 sz_junior_math 的 TP-04 模式 |
| S2-4 | 高考方向学科图谱 + 题库 | 同学家孩子（高考） | 同上；高中数学图谱规模显著更大 |
| S2-5 | VPS 部署运维化 | 阶段一试用的部署、HTTPS、事件日志备份、LLM key 与费用管理 | 阶段一可先以运维任务手工完成，本项是制度化 |
| S2-6 | 家庭间使用约定 / 未成年人数据告知 | 两个家庭共用 | 文档与流程，非代码 |
| S2-7 | 真实 PaddleOCR 运行时回归套件 | P1 已有本机适配打通（`eb93a39`）；CI 仍 Stub | 阶段二做可重复/CI 真机回归，与 P1 本机实证分开 |
