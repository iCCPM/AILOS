# AILOS 文档索引（唯一 Source of Truth 地图）

最高约束：`prompts/PHASE0_PRODUCT_CONSTITUTION.md`  
+ [CONSTITUTION_AMENDMENT_001.md](../prompts/CONSTITUTION_AMENDMENT_001.md)  
+ [CONSTITUTION_AMENDMENT_002.md](../prompts/CONSTITUTION_AMENDMENT_002.md)（现行范围读法）  
+ [CONSTITUTION_AMENDMENT_003.md](../prompts/CONSTITUTION_AMENDMENT_003.md)（Internet 自动采集进入 P1）

**当前阶段：PHASE 1 施工中。** Architecture Freeze v2 已生效；任务包权威见 [AILOS_TASK_PACKAGES.md](./AILOS_TASK_PACKAGES.md)。

---

## 1. 阅读顺序（Phase 0.6）

1. [AILOS_PRODUCT_MODEL.md](./AILOS_PRODUCT_MODEL.md)
2. [AILOS_THEORETICAL_FRAMEWORK.md](./AILOS_THEORETICAL_FRAMEWORK.md)
3. [AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md](./AILOS_CONSTRAINT_DRIVEN_LEARNING_LOOP.md) — 现行主环
4. [AILOS_CONSTRAINT_MODEL.md](./AILOS_CONSTRAINT_MODEL.md)
5. [AILOS_STUDENT_DIGITAL_TWIN_V2.md](./AILOS_STUDENT_DIGITAL_TWIN_V2.md) — 含 Emotion Layer
6. [AILOS_CCPM_LEARNING_ENGINE.md](./AILOS_CCPM_LEARNING_ENGINE.md)
7. [AILOS_SCHOOL_CONTEXT.md](./AILOS_SCHOOL_CONTEXT.md) — 学校主系统
8. [AILOS_CONTENT_ENGINE.md](./AILOS_CONTENT_ENGINE.md)
9. [AILOS_MISTAKE_ENGINE.md](./AILOS_MISTAKE_ENGINE.md)
10. [SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md](./SHENZHEN_JUNIOR_MATH_KNOWLEDGE_GRAPH.md) — L1/L2 + L3/L4 规范
11. [SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md](./SHENZHEN_JUNIOR_MATH_DEPENDENCY_GRAPH.md)
12. [AILOS_DATABASE_SCHEMA.md](./AILOS_DATABASE_SCHEMA.md)
13. [AILOS_TASK_PACKAGES.md](./AILOS_TASK_PACKAGES.md) — 含 **TP-00B** 前端契约与 Mock 原型
14. [PHASE0_6_RE_AUDIT_REPORT.md](./PHASE0_6_RE_AUDIT_REPORT.md)

仍有效底座：Learning Science、Data/Evidence/State、Deterministic Boundary、AI Architecture、Domain、Bounded Contexts、Event、State Machines、Buffer、Waste、Quality、Adaptive、GLOSSARY、TRACEABILITY。

历史附录（勿当内核）：

- [AILOS_LEARNING_LOOP.md](./AILOS_LEARNING_LOOP.md) SUPERSEDED
- [AILOS_STUDENT_DIGITAL_TWIN.md](./AILOS_STUDENT_DIGITAL_TWIN.md) SUPERSEDED
- [SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md](./SHENZHEN_JUNIOR_MATH_CONTENT_STRATEGY.md) SUPERSEDED
- [PHASE0_COMPLETION_REPORT.md](./PHASE0_COMPLETION_REPORT.md) §6 TP 细节 SUPERSEDED

---

## 2. Constitution 映射

| 主题 | 现行位置 |
|---|---|
| 05 知识图谱 | 深圳数学图谱（L1–L4）+ 依赖图；领域多 Subject |
| 06 Twin | Twin v2 + Emotion |
| 12 Planning | CCPM + School 约束 |
| 14 Mistake | DOMAIN 实体 + MISTAKE_ENGINE |
| 15 AI Tutor | AI_ARCHITECTURE 角色 + 能力域 |
| 内容策略 | CONTENT_ENGINE |
| 任务拆解 | TASK_PACKAGES（TP-00B–00E、TP-01–45） |
| 前端契约 | TP-00B–00E → `packages/contracts`；mock 字段对齐 DATABASE_SCHEMA / Goal 画像 |
| 目标画像 | PRODUCT_MODEL §7b；DOMAIN LearningGoal 扩展字段；全景层 TP-00D |
| 学生显示原则 | PRODUCT_MODEL §7a；品牌 Redmancy（GLOSSARY） |

---

## 3. 仓库现状

Phase 1 施工中（Architecture Freeze v2 已生效）。单体仓库：`apps/api`（Python）、`apps/web`（经 `packages/contracts` → HTTP → api → domain 接线：今日 / 地图 / Twin / 学校 / 错题 / 陪伴 / 采集 / 设置 / 说明等）、`packages/domain`、`packages/contracts` + CI。  
Web 已经 `contracts` → HTTP → api 接线（今日 / 地图 / Twin / 学校 / 错题 / 陪伴 / 采集 / 设置 / 说明等），不是 mock-only 原型；学生主路径去 fixture 与 published 内容包见 TP-41 / TP-42；试用发布见 TP-43；发布候选真实性与恢复门禁纠偏见 TP-44；P1 学生配置与发布候选最终收口见 **TP-45**。
边界权威：[packages/BOUNDARY.md](../packages/BOUNDARY.md)。业务能力按 TASK_PACKAGES 递进。
试用候选 commit 与测试基线：[P1_TRIAL_BASELINE.md](./P1_TRIAL_BASELINE.md)。
P1 关键链 published 覆盖矩阵：[P1_PUBLISHED_COVERAGE.md](./P1_PUBLISHED_COVERAGE.md)（显式 CLI 发布，禁止启动自动发布）。  
P1 试用手工部署 / 备份恢复：[../ops/README.md](../ops/README.md)（非 S2-5）。

本地试用与各页用法：[USER_GUIDE.md](./USER_GUIDE.md)（应用内路径 `/help`）。
