# apps/api

AILOS 应用层 HTTP 适配器占位。

依赖方向：`apps/api` → `packages/domain`。  
Web 只能通过本层发 Command / Query，见 [packages/BOUNDARY.md](../../packages/BOUNDARY.md)。

**TP-04：** `knowledge_map_partial_query` / `knowledge_points_query` / `knowledge_edges_query` — 字段对齐 `packages/contracts` `KnowledgeMapQuery`（`knowledge_points` / `knowledge_edges`）；按学生启用过滤。HTTP 路由仍待后续接线。
