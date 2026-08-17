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

### 本机 OCR（TP-22，`AILOS_OCR=paddle`）

CI / 默认仍为 `StubOcrTool`（`AILOS_OCR=stub` 或不设）。本机启用真实 PaddleOCR：

**钉死版本（Python 3.13 + Windows CPU，owner 2026-08-17 实证）：**

| 包 | 版本 |
|---|---|
| paddlepaddle | **3.2.2**（勿升 3.3.x：`create_predictor` JSON 空解析 / oneDNN PIR 已知坏） |
| paddleocr | 3.7.0 |
| paddlex | 3.7.2 |

```powershell
# 在 apps/api 下，使用本机 .venv
# 1) 先装 paddle CPU 轮子（官方源更稳）
uv pip install paddlepaddle==3.2.2 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/ --python .\.venv\Scripts\python.exe
# 2) 再装 OCR 栈（与 pyproject optional-extra `ocr` 一致）
uv pip install "paddleocr==3.7.0" "paddlex==3.7.2" --python .\.venv\Scripts\python.exe
# 或：uv sync --extra ocr   （若 PyPI 拉 paddle 失败，仍须先走上面官方源）
```

**Windows 中文用户名必读：** Paddle C++ 推理层打不开含非 ASCII 的 `~\.paddlex`。任选其一：

```powershell
# 推荐：仓库内 ASCII 缓存（已 gitignore）
$env:PADDLE_PDX_CACHE_HOME = "D:\cursor\ailos\.paddlex_cache"
# 或任意纯 ASCII 路径，例如 C:\ailos_paddlex_cache
```

未设置时，`PaddleOcrTool` 会在首次 import 前自动落到 `cwd/.paddlex_cache` 或 `C:\ailos_paddlex_cache`。

启用并自检：

```powershell
$env:AILOS_OCR = "paddle"
$env:PADDLE_PDX_CACHE_HOME = "D:\cursor\ailos\.paddlex_cache"
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = "True"
$env:PYTHONIOENCODING = "utf-8"
.\.venv\Scripts\python.exe -c "from ailos_domain.ai import PaddleOcrTool; r=PaddleOcrTool().analyze(r'D:\cursor\ailos\logs\ocr_test.png'); print(r['text']); assert '一元二次方程' in r['text']"
```

API 进程同样需要上述环境变量；错题拍照 `CaptureMistakePhoto` 经 `resolve_ocr_tool` 走真实引擎。pytest 仍强制 Stub（`PYTEST_CURRENT_TEST`）。
