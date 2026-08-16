# AILOS 包边界（T-W1）

权威上下文地图见 [docs/AILOS_BOUNDED_CONTEXTS.md](../docs/AILOS_BOUNDED_CONTEXTS.md)。

## 目录职责

| 路径 | 上下文 | 允许 | 禁止 |
|---|---|---|---|
| `apps/web` | Interface | 发 Command / Query、渲染 DTO | 直接改 Domain 状态；依赖 `packages/domain` 内部实现 |
| `apps/api` | Application | HTTP 适配、编排应用服务、调用 domain | 在 Web 层写掌握/情绪等内核 |
| `packages/domain` | Domain 内核 | 聚合、不变量、确定性规则 | 依赖 Web；LLM 作为状态源；积分/徽章/签到 |
| `packages/contracts` | Interface 契约 | Command/Query TS 类型；字段名对齐 DATABASE_SCHEMA | 领域写逻辑；游戏化字段 |

## 依赖方向

```text
apps/web  →  packages/contracts
apps/web  →  (HTTP Command/Query)  →  apps/api  →  packages/domain
```

反向依赖一律禁止。TP-06 已用架构测试执法（`apps/web/tests/architecture-boundary.test.ts` + domain 反向检查）。本文件与 `CODEOWNERS` 为骨架期约束。

## Phase 1 范围提醒

- 无积分、徽章、签到模块。
- 学科启用是配置（`enabled_subjects`），代码不硬编码学科为唯一领域。
- LLM 只提议，确定性规则写入。
- `pending_tps` 语义与 mock→HTTP 接线归属见 `docs/AILOS_TASK_PACKAGES.md` TP-00B 表下说明（无独立 HTTP 传输层 TP）。
