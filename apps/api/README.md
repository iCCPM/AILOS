# apps/api

AILOS 应用层（TP-06 Command/Query 边界 + TP-19 HTTP 切片 + TP-21 Content）。

依赖方向：`apps/api` → `packages/domain`。  
Web 只能通过本层发 Command / Query，见 [packages/BOUNDARY.md](../../packages/BOUNDARY.md)。

**应用层入口：** `ailos_api.application` — `QueryGateway`（只读）与 `dispatch_command`。

**HTTP（TP-19 / TP-21）：** `ailos_api.http_app:app` — FastAPI：
- `GET /health`
- `GET /queries/companion-chat` → `CompanionChatQuery`
- `GET /queries/content-sources` → `ContentSourcesQuery`（无专用前端页）
- `POST /commands` → tutor + content（`AddSiteSource` / `RemoveSiteSource` /
  `IngestContentPaste` / `UpdateCrawlPolicy` 等）

本地：`uvicorn ailos_api.http_app:app --reload --app-dir src`（需已 `pip install -e ./packages/domain` 与 `pip install -e "./apps/api[dev]"`）。

### TP-34 智能采集（可选运行时依赖）

```bash
uv sync --extra smart-crawl
playwright install chromium   # 一次性本机步骤；CI 不需要
```

站点源开启「使用智能采集」后，控制台可触发 `RunSmartExtract`。LLM 档案复用设置中心 ModelProfile（优先 flash/mini），禁止另配 key。
