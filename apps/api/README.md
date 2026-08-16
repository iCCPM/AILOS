# apps/api

AILOS 应用层（TP-06 Command/Query 边界）。

依赖方向：`apps/api` → `packages/domain`。  
Web 只能通过本层发 Command / Query，见 [packages/BOUNDARY.md](../../packages/BOUNDARY.md)。

**应用层入口：** `ailos_api.application` — `QueryGateway`（只读）与 `dispatch_command`（校验信封后拒绝业务写入；后续 TP 再挂处理器）。

**已落地 Query 适配：** knowledge map / skills / mastery_competency 等字段对齐 `packages/contracts`。  
**HTTP 路由：** 仍为占位；无独立传输层 TP（缺口见 TASK_PACKAGES TP-00B 说明）。
