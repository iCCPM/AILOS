# AILOS

面向深圳初中生的 AI Learning Operating System。  
领域支持初中/高中五学科；**Phase 1 仅启用**深圳初中数学（北师大版 / 深圳中考）。

蓝图：[docs/INDEX.md](docs/INDEX.md)  
使用说明：[docs/USER_GUIDE.md](docs/USER_GUIDE.md)（Web 内「说明」页 `/help`）  
宪法与修正案：`prompts/PHASE0_PRODUCT_CONSTITUTION.md`、`AMENDMENT_001`、`AMENDMENT_002`。  
施工纪律：[AGENTS.md](AGENTS.md) · 任务包：[docs/AILOS_TASK_PACKAGES.md](docs/AILOS_TASK_PACKAGES.md)

当前：**PHASE 1 施工中**（Architecture Freeze v2 已生效）。

## 仓库边界（OD-STACK）

| 路径 | 职责 |
|---|---|
| `apps/web` | TypeScript Interface — 只发 Command / Query；经 contracts→HTTP 接线（非仅五页 mock） |
| `apps/api` | Python 应用层适配器 |
| `packages/domain` | Python 确定性领域内核 |
| `packages/contracts` | Command/Query TS 契约（字段对齐 DATABASE_SCHEMA） |
| `packages/BOUNDARY.md` | 依赖方向与禁令（T-W1） |
| `ops/` | P1 手工试用部署、备份恢复、回滚（TP-43；非 S2-5） |

依赖只允许：`web → contracts`；`web → api → domain`。详见 [packages/BOUNDARY.md](packages/BOUNDARY.md)。

## 本地检查（与 CI 对齐）

```bash
# Python
python -m pip install -e "./packages/domain[dev]"
python -m pip install -e "./apps/api[dev]"
ruff check packages/domain apps/api
pytest packages/domain
pytest apps/api

# TypeScript（根目录 workspaces）
npm ci
npm run lint
npm test

# 前端原型
npm run dev:web
```
