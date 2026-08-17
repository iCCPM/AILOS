# 逻辑数据库 Schema

**Status:** Phase 0.6 Canonical  
**标签：** 表结构 `[P1 构建]`；迁移实现属 TP-25  
**对齐：** [AILOS_DATA_EVIDENCE_STATE_MODEL.md](./AILOS_DATA_EVIDENCE_STATE_MODEL.md) 的 BKT/FSRS 字段。禁止另造 `mastery_score` 单列真相。

本文件是逻辑模型（类型/必填/索引/事件溯源），不是 migration SQL。

约定：`id` 均为 UUID。时间 `timestamptz`。枚举用文本 + 检查约束。

---

## 1. 事件溯源

`learning_event` 为追加日志。投影表可重建。  
`causation_event_id` 指向导致本次写投影的事件。

| 列 | 类型 | 必填 | 索引 |
|---|---|---|---|
| event_id | uuid PK | 是 | PK |
| event_type | text | 是 | (student_id, occurred_at) |
| occurred_at | timestamptz | 是 | 同上 |
| student_id | uuid | 是 | 是 |
| session_id | uuid | 否 | 是 |
| task_id | uuid | 否 | 是 |
| producer_context | text | 是 | |
| schema_version | text | 是 | |
| payload | jsonb | 是 | GIN 可选 |
| content_refs | jsonb | 否 | |
| causation_id | uuid | 否 | |
| correlation_id | uuid | 否 | |

对应 EVENT_MODEL 信封。禁止 UPDATE。

---

## 2. KnowledgePoint（L1–L4）

| 列 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | text PK | 是 | 如 `ALG-QUAD-L4-disc` |
| subject | text | 是 | Mathematics / Chinese / English / Physics / Chemistry |
| stage | text | 是 | junior_7_9 / senior_10_12 |
| level | smallint | 是 | 1–4 |
| parent_id | text | L2+ | Contains 父节点；图边另存 |
| name | text | 是 | |
| description | text | 是 | |
| grade | text | 是 | 7/8/9/10/11/12 |
| difficulty | numeric(3,2) | 是 | 0–1 |
| importance | numeric(3,2) | 是 | 0–1 |
| estimated_learning_time_min | int | 是 | |
| exam_weight | numeric(4,3) | 否 | |
| content_pack | text | 否 | 如 sz_junior_math，**配置不是禁令** |
| status | text | 是 | draft/published/deprecated |
| bnup_ref | jsonb | 否 | |
| curriculum_ref | text | 否 | |

索引：`(subject, stage, level, status)`，`parent_id`。

`knowledge_edge`：`from_id, to_id, type, UNIQUE(from_id,to_id,type)`。

---

## 3. Skill 与矩阵

| 列 | 类型 | 必填 |
|---|---|---|
| skill_id | text PK | 是 |
| bloom_level | text | 是 | recall/understand/apply/analyze/evaluate/create |
| description | text | 是 |
| subject | text | 否 | 学科专项技能可空=通用 Bloom |

`knowledge_point_skill`（矩阵，不是树）：

| 列 | 必填 |
|---|---|
| knowledge_point_id | 是 |
| skill_id | 是 |
| PK (knowledge_point_id, skill_id) | |

---

## 4. Question / ContentItem

`content_item` 是入库流水线对象；`question` 是可评估投影（1:1 或 1:n 子问）。

| content_item | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| source_layer | text | 是 | official/student/internet/ai |
| source_url | text | 否 | Internet/粘贴保留来源 URL（Amendment 003） |
| collected_at | timestamptz | 否 | 采集时间；Internet 层必填 |
| raw_refs | jsonb | 否 |
| pipeline_status | text | 是 | ingested…published/rejected |
| fingerprint | text | 是 | UNIQUE（published 去重键） |
| l2_id | text | published 时是 |
| l4_id | text | 否 | L2 有已发布 L4 时必填（2026-08-17 收紧）；仅无 L4 的 L2 可缺但须 incomplete_tag |
| incomplete_tag | boolean | 是 | 缺 L4 时必须 true 且 L2 须无 L4 后代；禁止静默缺省 |
| subject | text | 是 |
| difficulty_est | numeric | 否 |
| quality_reviewer | text | 否 |
| created_at | timestamptz | 是 |

| question | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| content_item_id | uuid | 是 |
| stem | text | 是 |
| spec | jsonb | 是 | 选项/答案 schema |
| competency | text | 是 | Bloom |
| knowledge_point_ids | text[] | 是 |
| skill_ids | text[] | 是 |
| status | text | 是 |

索引：`fingerprint`，`(subject, status)`，GIN `knowledge_point_ids`。

---

## 4b. Content Engine 采集（TP-21 / Amendment 003）

`content_item` 字段权威仍见 §4；本节仅新增采集调度与站点源逻辑表。  
不设 robots/ToS 前置门槛、无白名单；`crawl_policy` 为工程自我保护参数（防封 IP），默认保守，所有者可调高或关闭。

| site_source | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| name | text | 是 |
| base_url | text | 是 |
| enabled | boolean | 是 |
| notes | text | 否 |
| smart_extract | boolean | 是 | TP-34；默认 false；开启后可用 browser-use 智能采集 |
| created_at | timestamptz | 是 |

| crawl_idle_window | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| start_local | time | 是 | 空闲窗起点（本地墙钟） |
| end_local | time | 是 | 空闲窗终点（半开区间）；可跨日 |
| label | text | 否 |
| enabled | boolean | 是 |

| crawl_policy | 类型 | 必填 | 默认 |
|---|---|---|---|
| id | text | 是 | 单行配置键，如 `default` |
| max_concurrent | int | 是 | 1 |
| request_interval_seconds | numeric | 是 | 5.0 |
| max_urls_per_run | int | 是 | 20 |
| enabled | boolean | 是 | true |

| crawl_fetch_log | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| site_source_id | uuid | 是 |
| url | text | 是 |
| started_at | timestamptz | 是 |
| finished_at | timestamptz | 是 |
| status | text | 是 | ok / skipped_idle / skipped_policy / error / duplicate_skip |
| detail | text | 否 |
| content_item_id | uuid | 否 |
| trigger_source | text | 是 | `manual` / `auto`（TP-30；默认 `auto`） |

索引：`site_source(base_url)`，`crawl_fetch_log(site_source_id, started_at)`。

---

## 4c. App Settings（TP-28/32 — 基础设施配置，非领域状态）

配置变更**不写**领域事件、**不进** Evidence。API key 仅本地表存储；Query 回显脱敏（前后各 4 位）；禁止写入日志 / 审计哈希原文。

| api_key_store | 类型 | 必填 |
|---|---|---|
| key_ref | text PK | 是 |
| secret_value | text | 是 | 本地密钥；禁止日志/事件 |
| created_at | timestamptz | 是 |

| model_profile | 类型 | 必填 | 默认 |
|---|---|---|---|
| profile_id | text PK | 是 | |
| display_name | text | 是 | |
| provider | text | 是 | stub；实际厂商 id（deepseek/kimi/opencode…），非协议名 |
| model_id | text | 是 | stub-model:v1 |
| endpoint | text | 否 | |
| api_key_ref | text FK | 否 | → api_key_store |

| model_route | 类型 | 必填 | 默认 |
|---|---|---|---|
| role | text | 是 | 与 AIRole 对齐 |
| capability | text | 是 | 空串 = dialogue |
| provider | text | 是 | stub（自档案反规范化；厂商 id） |
| model_id | text | 是 | stub-model:v1（自档案反规范化） |
| endpoint | text | 否 | 自档案反规范化 |
| api_key_ref | text FK | 否 | → api_key_store（自档案） |
| profile_ref | text FK | 否 | → model_profile（权威绑定） |

复合主键：`(role, capability)`。路由解析经 `profile_ref` 取 endpoint/model/key；保存档案时复用既有 `api_key_ref` 覆盖写，禁止孤儿 key。

| planning_policy | 类型 | 必填 | 默认 |
|---|---|---|---|
| id | text PK | 是 | `default` |
| exam_priority_hours | numeric | 是 | 48 |
| homework_due_hours | numeric | 是 | 24 |

`crawl_policy` / `crawl_idle_window` 编辑入口唯一为设置中心（控制台只读）。

---

## 5. Mastery / Snapshot（对齐 BKT + FSRS）

**挂载键：** `(student_id, knowledge_point_id)` 且 `knowledge_point.level=4`。  
L2 上卷为读模型，不单独当 BKT 真相。P1 若某节点尚无 L4，允许临时挂 L2 并 `grain='l2_fallback'`。

| mastery_state | 类型 | 必填 | 来源 |
|---|---|---|---|
| student_id | uuid | 是 | |
| knowledge_point_id | text | 是 | L4 |
| p_know | numeric(6,5) | 是 | BKT |
| p_init, p_learn, p_slip, p_guess | numeric | 是 | BKT 参数（可默认） |
| retrievability | numeric(6,5) | 是 | FSRS R |
| stability_days | numeric | 是 | FSRS S |
| difficulty | numeric | 是 | FSRS D |
| fsrs_due_at | timestamptz | 否 | |
| last_rating | smallint | 否 | 1–4 |
| transfer_readiness | numeric | 是 | 默认 0 |
| confidence_of_estimate | numeric | 是 | |
| grain | text | 是 | l4 / l2_fallback |
| algorithm_bkt | text | 是 | bkt:v1 |
| algorithm_fsrs | text | 是 | fsrs:v6 |
| updated_at | timestamptz | 是 | |
| last_event_id | uuid | 是 | 溯源 |
| PK | (student_id, knowledge_point_id) | | |

`mastery_snapshot`：同上字段快照 + `snapshot_id` + `taken_at` + `twin_version`。不可变。

`mastery_competency`：`(student_id, knowledge_point_id, bloom_level, value)` — Bloom 向量，不塞进单一 mastery 列。

禁止列：`mastery_percent`、`completed` 作为掌握真相。

---

## 6. Evidence

与 DATA_EVIDENCE 最小字段一致：

| 列 | 类型 | 必填 |
|---|---|---|
| evidence_id | uuid | 是 |
| student_id | uuid | 是 |
| event_ids | uuid[] | 是 |
| knowledge_point_ids | text[] | 是 |
| competency | text | 是 |
| type | text | 是 |
| polarity | text | 是 |
| weight | numeric | 是 |
| validity | jsonb | 是 |
| confidence | numeric | 是 |
| status | text | 是 | proposed/committed/disputed/superseded |
| algorithm | text | 是 |
| created_at | timestamptz | 是 |

索引：`(student_id, status, created_at)`。

---

## 7. Mistake

| 列 | 类型 | 必填 |
|---|---|---|
| id | uuid | 是 |
| student_id | uuid | 是 |
| source_attempt_id | uuid | 否 |
| image_ref | text | 否 |
| ocr_text | text | 否 |
| error_type | text | 分类后是 | 8 类 |
| root_family | text | 否 | 5 族 |
| kp_ids | text[] | 分类后是 |
| state | text | 是 | DOMAIN 生命周期 |
| pattern_id | uuid | 否 |
| last_event_id | uuid | 是 |
| variant_question_id | uuid | 否 | TP-22 变式题引用（TP-25 持久化） |
| ocr_confidence | numeric | 否 | TP-22 OCR 置信度（TP-25 持久化） |

---

## 8. TwinState / EmotionState

`twin_state`：版本化投影头。

| 列 | 必填 |
|---|---|
| twin_version | 是 PK with student |
| student_id | 是 |
| goal_id | 否 |
| drum_constraint_id | 否 |
| taken_at | 是 |
| payload | 是 jsonb（各层只读摘要） |
| rebuilt_from_event_id | 是 |

`emotion_state`：

| 列 | 类型 | 必填 | 说明 |
|---|---|---|---|
| student_id | uuid | 是 | PK 当前行 |
| confidence | numeric(3,2) | 是 | 0–1 |
| frustration | numeric(3,2) | 是 | |
| anxiety | numeric(3,2) | 是 | |
| boredom | numeric(3,2) | 是 | |
| engagement | numeric(3,2) | 是 | |
| source | text | 是 | rule / hybrid_commit |
| ai_proposal | jsonb | 否 | 未 commit 不写五维 |
| updated_at | timestamptz | 是 | |
| last_event_id | uuid | 是 | |

**写入纪律（TP-24）：** 仅规则服务（`emotion-rule:v1`）写入五维；AI 提案经 `hybrid_commit` 且必须携带行为事件证据，否则拒绝且不落库。Planning 读 `anxiety`/`frustration`≥0.7 触发降载（不改 Drum/学校优先级语义）。  
深度情感模型特征列：`[仅架构占位]` 不建。

---

## 9. Student Profile（配置）

| 列 | 必填 | 例 |
|---|---|---|
| student_id | 是 | |
| enabled_subjects | text[] | 是 | `{Mathematics}` |
| target_exam | text | 是 | shenzhen_zhongkao / guangdong_gaokao |
| stage | text | 是 | junior_7_9 |
| content_packs_enabled | text[] | 是 | `{sz_junior_math}` |

学生 B：`enabled_subjects={}`，`target_exam=guangdong_gaokao`，packs 空。`[P1 构建]` 占位行可建。

---

## 9b. LearningGoal / LearningObjective（TP-11 落地，2026-08-16 补）

**对齐：** 字段语义权威见 DOMAIN_MODEL §2.2/§2.3；状态迁移权威见 STATE_MACHINES §1；事件权威见 EVENT_MODEL §1。本节只做逻辑落地，不重复定义语义。

| learning_goal | 类型 | 必填 | 约束 / 来源 |
|---|---|---|---|
| goal_id | uuid | 是 | PK |
| student_id | uuid | 是 | FK |
| title | text | 是 | |
| state | text | 是 | Draft/Active/Paused/AtRisk/Achieved/Abandoned 检查约束；迁移仅允许 STATE_MACHINES §1 合法路径 |
| success_criteria | jsonb | 是 | Draft→Active 前置之一 |
| deadline | date | 否 | |
| domain_ids | text[] | 是 | Active 前必须绑定知识域 |
| time_policy_ref | text | 否 | Draft→Active 前置之一（TimeProfile 可用） |
| target_school | text | 否 | |
| reference_cutoff | numeric | 否 | 仅家长视图（Phase 1 不建），学生视图禁止渲染 |
| subject_target_profiles | jsonb | 是 | 结构见 DOMAIN_MODEL §2.2；`subject` 必须 ∈ `student_profile.enabled_subjects`（**未启用学科的 Goal 拒绝创建/激活**） |
| created_at, updated_at | timestamptz | 是 | |
| last_event_id | uuid | 是 | 溯源 |

`learning_objective`：`objective_id` uuid PK、`goal_id` uuid FK、`knowledge_point_ids` text[]、`competency_targets` jsonb（Bloom 目标）、`mastery_threshold` numeric(4,3)。生命周期随 Goal。

**Achieved 禁止条件：** 仅「全部任务 Completed」不得置 Achieved；需总结性 Evidence + 掌握阈值（+ 配置的 Transfer），判定为确定性规则，无 LLM 路径。

---

## 10. School

`school_calendar`、`semester`、`class_schedule`、`teaching_progress`、`exam_schedule`、`homework_item`：字段见 SCHOOL_CONTEXT。  
`homework_item.content_item_id` FK 可选。  
`teaching_progress` **无** mastery 外键。

---

## 11. 事件 → 表

| 事件 | 写入 |
|---|---|
| *（全部） | learning_event 追加 |
| GoalCreated / GoalUpdated | learning_goal |
| GoalActivated / GoalPaused / GoalMarkedAtRisk / GoalAchieved / GoalAbandoned | learning_goal.state |
| EvidenceCreated | evidence |
| MasteryUpdated | mastery_state + mastery_snapshot |
| Mistake* | mistake |
| EmotionStateUpdated | emotion_state |
| ConstraintRecalculated | twin_state.payload.constraint |
| HomeworkCaptured | homework_item + content_item |
| ContentPublished | content_item/question |

---

## 12. 测试

- mastery_state 重放与 DATA_EVIDENCE 黄金向量一致。
- 无 `mastery_percent` 列。
- emotion_state 无 AI 直接 UPDATE 路径（仅规则服务）。
- content：未 Review 不可选题；空闲窗外调度拒绝；指纹去重不产生第二条 published；站点源可增删（TP-21）。
