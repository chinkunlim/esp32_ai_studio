# ESP32 MicroPython AI Studio (`esp32_ai_studio`)

專為 **CIRCUS Pi EZ Start Kit+ (ESP-32S)** 開發板設計的本機 AI MicroPython 網頁工作台。
輸入功能需求後透過 OpenAI (ChatGPT) API 產生附帶完整 Docstring 與 `Args:` 註解的 MicroPython 程式碼，支援 USB 自動偵測連線、13 項板載 GPIO 匹配檢查、Input 即時監控、Output 網頁一鍵測試、依需求持續修正程式，以及一鍵燒錄到 ESP32。

## 一鍵安裝與啟動

```bash
chmod +x install.sh && ./install.sh
uv run esp32-ai-studio-server
```

啟動後於瀏覽器開啟：`http://127.0.0.1:8000`

1. 點選右上角 **「⚙️ 設定 API Key」**，輸入您自己的 OpenAI API Key（安全寫入本機 `.env`，不會進 Git）並可點 **「🔌 測試連線」** 驗證。
2. 透過 USB 接上 **EZ Start Kit+ (ESP-32S)**（需已燒錄 MicroPython 韌體），網頁會自動偵測序列埠、連線並執行 13 項板載腳位檢查。
3. 選擇模型（預設啟用 **省錢保護模式**，選用 `gpt-4o-mini` 並封鎖高價 `-pro` 系列），輸入需求或點選快捷範例，即可產生、修正、保留或燒錄 `main.py`。

## 更新方式（保留既有資料與設定）

```bash
git pull
./install.sh
```

`install.sh` 會自動保留既有 `.env` 與 `DATA_DIR` 內已保留的程式資料夾（`DATA_DIR/output/saved_programs/`），不會覆蓋使用者資料。

## CIRCUS Pi EZ Start Kit+ (ESP-32S) 內建腳位

- **Input**：光感測器 (`IO1 / GPIO39`)、可變電阻 (`IO2 / GPIO34`)、按鍵 A (`IO11 / GPIO5`, `PULL_UP`)、按鍵 B (`IO15 / GPIO36`)、紅外線接收 (`IO3 / GPIO33`)、DHT11 (`IO7 / GPIO15`)
- **Output**：蜂鳴器 (`IO0 / GPIO14`)、紅燈 (`IO4 / GPIO16`)、黃燈 (`IO5 / GPIO12`)、綠燈 (`IO6 / GPIO13`)、繼電器 (`IO13 / GPIO25`)、RGB NeoPixel x3 (`IO16 / GPIO26`)、OLED I2C SSD1306 (`IO17 SCL: GPIO22`, `IO18 SDA: GPIO21`)

## 開發與測試

```bash
uv run pytest -v
uv run ruff check .
uv run mypy
python3 scripts/agentctl.py check
```
