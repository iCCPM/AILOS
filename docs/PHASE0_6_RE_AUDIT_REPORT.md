# Phase 0.6 Re-Audit Report — Architecture Freeze v2

**状态：文档重构完成，等待人工审阅。禁止编码。**  
**生效文件：** [CONSTITUTION_AMENDMENT_002.md](../prompts/CONSTITUTION_AMENDMENT_002.md)

未删除任何已冻结内核文档。Learning Science、Constraint、CCPM、Learning Loop、Event Model、Deterministic Boundary 均保留；冲突句改为「Phase 1 仅启用」或 SUPERSEDED 指向。

---

## 1. 修改 / 新增 / 保留

### 新增

| 路径 | 标签 |
|---|---|
| `prompts/CONSTITUTION_AMENDMENT_002.md` | 治理 |
| `docs/AILOS_CONTENT_ENGINE.md` | `[P1 构建]` + Internet 最小版 |
| `docs/AILOS_MISTAKE_ENGINE.md` | `[P1 构建]` |
| `docs/AILOS_SCHOOL_CONTEXT.md` | `[P1 构建]` 最小；同步占位 |
| `docs/AILOS_DATABASE_SCHEMA.md` | `[P1 构建]` |
| `docs/AILOS_TASK_PACKAGES.md` | TP 修订权威 |
| `docs/PHASE0_6_RE_AUDIT_REPORT.md` | 本文件 |

### 修改（受影响）

INDEX、TRACEABILITY、GLOSSARY、README、DOMAIN_MODEL、TWIN_V2、AI_ARCHITECTURE、BOUNDED_CONTEXTS、EVENT_MODEL、DETERMINISTIC_AI_BOUNDARY、DATA_EVIDENCE_STATE、PRODUCT_MODEL、CONSTRAINT_DRIVEN_LOOP、CCPM、KNOWLEDGE_GRAPH、CONTENT_STRATEGY（SUPERSEDED 头）、PHASE0_DECISIONS、PHASE0_COMPLETION_REPORT §6、AMENDMENT_001 条款 10。

### 保留（冻结内核，未改步骤语义）

THEORETICAL_FRAMEWORK、CONSTRAINT_MODEL、LEARNING_BUFFER、WASTE、QUALITY、ADAPTIVE、LEARNING_SCIENCE、STATE_MACHINES、DEPENDENCY_GRAPH、旧 Learning Loop / Twin v1（仍为附录）。

---

## 2. 架构变化

1. **学科解冻：** Subject × 学段是领域能力；`enabled_subjects` / `target_exam` 是配置。学生 A = 数学+深圳中考；学生 B = 高考占位未启用。
2. **粒度：** Mastery 挂 L4；L2 上卷；L3 课时；KP×Bloom = **矩阵**。ALG-QUAD 展开到 L4。
3. **Twin：** 新增 Emotion Layer；规则写、AI 提议。
4. **School：** 新 Bounded Context；学校主、AILOS 辅；作业/考试优先。
5. **Content：** 四层来源 + 统一流水线；废除「禁止爬取」领域禁令。
6. **Mistake：** 独立引擎文档，实体仍在 DOMAIN。
7. **AI：** 五能力域显式化。
8. **Schema / TP：** 逻辑表 + TP-01–25。

---

## 3. 新增领域与数据模型（摘要）

- EmotionState、School* 、ContentItem、KnowledgePoint.level、KnowledgePointSkill、mastery.grain、student_profile 配置列。  
- 字段级定义见 DATABASE_SCHEMA；与 BKT `p_know/p_*`、FSRS `R/S/D/due` 对齐，无 `mastery_percent`。

---

## 4. 范围标签汇总

| 能力 | 标签 |
|---|---|
| 多学科领域模型 | 领域能力；启用属配置 |
| Phase 1 只开 sz_junior_math / 学生 A | `[P1 构建]` |
| 学生 B 高考占位 | `[P1 构建]` 空配置 |
| L1/L2 权威 + ALG-QUAD L3/L4 | `[P1 构建]` |
| 全量 L3/L4 其他节点 | `[仅架构占位]` |
| Emotion 五维+行为规则 | `[P1 构建]` |
| 深度情感计算 | `[仅架构占位]` |
| 学校日历+考试+作业拍照 | `[P1 构建]` |
| 课表官方同步 / 多班级 | `[仅架构占位]` |
| Content Official+Student | `[P1 构建]` |
| Internet 采集最小版 | `[P1 构建最小版]` |
| 全自动多站爬虫 | `[仅架构占位]` |
| Mistake OCR 闭环 | `[P1 构建]` |
| Schema 迁移 | `[P1 构建]` |
| 英语/物理等插件内容 | `[仅架构占位]` |

Phase 1 最小启用保持：1 名中考学生、sz_junior_math、情绪最小、学校最小。

---

## 5. Phase 1 就绪度检查表

| # | 项 | 文档 | 编码 |
|---|---|---|---|
| 1 | 学科领域 vs 产品启用分离 | 是 | 否 |
| 2 | L4 Mastery 粒度论证 | 是 | 否 |
| 3 | Emotion 边界 | 是 | 否 |
| 4 | School 优先级 | 是 | 否 |
| 5 | Mistake 深化不重复定义 | 是 | 否 |
| 6 | Content Engine 流水线 | 是 | 否 |
| 7 | AI 能力域 | 是 | 否 |
| 8 | 逻辑 Schema 对齐 FSRS/BKT | 是 | 否 |
| 9 | TP-01–25 含交付物/工时/AC | 是 | 否 |
| 10 | 人工批准 Amendment 002 | **待** | — |
| 11 | OD-REUSE / OD-STACK | 仍待批 | — |

**结论：Architecture Freeze v2 文档已齐；不具备未经批准即编码的条件。**

---

## PHASE 0.6 COMPLETE
