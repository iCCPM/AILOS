# packages/domain

AILOS 确定性领域内核。

- Web（`apps/web`）不得 import 本包内部实现。
- 禁止积分 / 徽章 / 签到实体。
- **TP-02：** `Account`（Identity）与 `Student` 聚合分离；`enabled_subjects` / `target_exam` 为产品配置；夹具 `load_student_a` / `load_student_b`。
- 边界说明见 [BOUNDARY.md](../BOUNDARY.md)。
