# HTTP API（FastAPI）

- 路由：`app.py` 的 `create_app()`；輸入輸出格式：`schemas.py`（在這裡驗證，進到 services 前轉成 domain 物件）。
- 伺服器只綁 `127.0.0.1`（`.env` 的 `HTTP_HOST` / `HTTP_PORT`），不要改成 `0.0.0.0`。

啟動（開發用）：

```bash
uv run esp32-ai-studio-server
```

開啟 http://127.0.0.1:8000/docs 可以看到自動產生的 API 文件並直接測試（不要用 localhost）。

同一個伺服器也提供 MCP（`/mcp`）給 AI Agent；不開伺服器時 Agent 可用 `uv run esp32-ai-studio-mcp`（stdio）。
Open WebUI、Claude Code、Antigravity、OpenCode 等怎麼接，見 [`docs/INTEGRATIONS.md`](../../../../docs/INTEGRATIONS.md)。
