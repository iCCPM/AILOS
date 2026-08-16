# packages/domain

AILOS 确定性领域内核。

- Web（`apps/web`）不得 import 本包内部实现。
- 禁止积分 / 徽章 / 签到实体。
- **TP-02：** `Account`（Identity）与 `Student` 聚合分离；`enabled_subjects` / `target_exam` 为产品配置；夹具 `load_student_a` / `load_student_b`。
- **TP-03：** `events` — 统一信封、`InMemoryEventStore` 追加幂等、确定性 `replay`（不调 LLM）。
- **TP-04：** `knowledge` — L1/L2 发布图、7 类边、前置闭包、ALG-QUAD L3/L4 范例；派发按 `enabled_subjects` 过滤；Mastery 挂 L4 / 显式 `l2_fallback`。
- 边界说明见 [BOUNDARY.md](../BOUNDARY.md)。
