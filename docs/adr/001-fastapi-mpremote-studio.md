# ADR-001：Use FastAPI + mpremote + Protocol DI for ESP32 AI Studio

- **狀態**：Accepted
- **日期**：2026-12-08
- **Agent**：`Antigravity`
- **任務**：`-`

## 1. 背景與問題

需要建立一個可透過網頁輸入功能需求、呼叫 OpenAI (ChatGPT) API 產生 MicroPython 程式碼、檢查硬體腳位並燒錄至 CIRCUS Pi EZ Start Kit+ (ESP-32S) 的開發工作台，同時遵守專案單向分層架構與 `.env` 金鑰隔離規範。

## 2. 評估過的方案

| 方案 | 優點 | 缺點 |
|---|---|---|
| A：純前端 Web Serial API | 不需本機 Python 後端 | 僅限 Chrome/Edge、實作 Raw REPL 與自動補齊 `ssd1306.py` 較脆弱、API Key 需暴露在瀏覽器 |
| B：FastAPI + `mpremote` + `Protocol` 依賴注入 | 跨瀏覽器可用、可利用本機 `mpremote` 穩定燒錄並自動附帶 `firmware/ssd1306.py`、`.env` 金鑰不外洩、`services` 不依賴 `adapters` | 需於本機執行 `uv run esp32-ai-studio-server` |

## 3. 決策與理由

採用 **方案 B（FastAPI + `mpremote` + `Protocol` DI）**：`entrypoints` 注入 `OpenAICodegenAdapter` 與 `Esp32SerialAdapter` 實作至 `services/studio.py` 的 `CodegenPort` / `Esp32Port`，同時維持 HTTP 與 MCP 工具介面一致。

## 4. 影響與代價

- **正面影響**：Safari/Chrome 皆可使用、`.env` 與 `DATA_DIR` 嚴格隔離於專案外、單元測試可用 `MockTransport` 與 `unittest.mock` 完全離線執行。
- **代價**：需在目標電腦安裝 `uv` 與 `mpremote`。
