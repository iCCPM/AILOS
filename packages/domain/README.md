# packages/domain

AILOS 确定性领域内核。

- Web（`apps/web`）不得 import 本包内部实现。
- 禁止积分 / 徽章 / 签到实体。
- **TP-02：** `Account`（Identity）与 `Student` 聚合分离；`enabled_subjects` / `target_exam` 为产品配置；夹具 `load_student_a` / `load_student_b`。
- **TP-03：** `events` — 统一信封、`InMemoryEventStore` 追加幂等、确定性 `replay`（不调 LLM）。
- 边界说明见 [BOUNDARY.md](../BOUNDARY.md)。
