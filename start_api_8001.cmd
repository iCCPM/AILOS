@echo off
cd /d D:\cursor\ailos\apps\api
set CI=
set AILOS_DATABASE_URL=postgresql://ailos:ailos@localhost:54329/ailos
set AILOS_EVENT_STORE=postgres
set AILOS_AI_PROVIDER=live
set AILOS_CONTENT_SEARCH=bing
set AILOS_CONTENT_FETCHER=httpx
uv run --no-sync uvicorn ailos_api.http_app:app --port 8001 >> D:\cursor\ailos\logs\api-8001.log 2>&1
