# 系統架構 (`esp32_ai_studio`)

## 分層架構（嚴格單向：`entrypoints ➔ adapters ➔ services ➔ domain ➔ config`）

- **`config/`**：唯一讀取 `.env` 與環境變數的層（`settings.py`、`logging_setup.py`），負責 `OPENAI_API_KEY` 遮罩與 `0o600` 權限儲存。
- **`domain/`**：純資料模型（`MODEL_CATALOG`、`EZ_START_KIT_PINOUT`、`GenerateCodeRequest`、`HardwareCheckResult`、`SavedProgramInfo` 等）。
- **`services/`**：核心業務邏輯（`studio.py`），透過 `CodegenPort` 與 `Esp32Port` `Protocol` 介面呼叫外部能力，不直接依賴 `adapters`。
- **`adapters/`**：
  - `openai_codegen.py`：OpenAI Chat Completions 呼叫、模型成本防護（封鎖 `-pro` 模型）、`gpt-5*`/`o3` `reasoning_effort="low"` 適配與 `GET /v1/models` 連線測試。
  - `esp32_serial.py` / `esp32_hardware.py`：透過 `mpremote` 與 `pyserial` 執行 USB 序列埠掃描、`main.py` 與 `firmware/ssd1306.py` 上傳、13 項 GPIO 硬體匹配檢查、Input 即時取樣與 Output 互動測試。
- **`entrypoints/`**：
  - `http/app.py`：FastAPI REST API 與靜態網頁掛載（`web/`）。
  - `mcp_server.py`：MCP 工具入口（`list_esp32_models`、`list_esp32_ports`、`check_esp32_gpio`、`generate_esp32_code`、`upload_esp32_code`、`save_esp32_program`）。
