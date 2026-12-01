#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "=== ESP32 MicroPython AI Studio — 一鍵安裝與初始化 ==="

if ! command -v uv >/dev/null 2>&1; then
  echo "❌ 找不到 uv，請先安裝：https://docs.astral.sh/uv/"
  exit 1
fi

echo "1. 同步 Python 相依套件 (uv sync)..."
uv sync

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  echo "2. 建立本機 .env 設定檔..."
  cp .env.example .env
  chmod 600 .env
else
  echo "2. 保留既有 .env 設定（不會覆蓋您的 API Key）。"
fi

DATA_DIR_LINE=$(grep -E '^DATA_DIR=' .env 2>/dev/null | head -n 1 || true)
DATA_DIR_VAL="${DATA_DIR_LINE#DATA_DIR=}"
DATA_DIR_VAL="${DATA_DIR_VAL:-../../projects-data/esp32-ai-studio}"
if [[ "$DATA_DIR_VAL" != /* ]]; then
  DATA_DIR_VAL="$(pwd)/$DATA_DIR_VAL"
fi

echo "3. 初始化資料目錄 ($DATA_DIR_VAL)..."
mkdir -p "$DATA_DIR_VAL/output/saved_programs" "$DATA_DIR_VAL/logs"

echo ""
echo "✅ 安裝完成！啟動伺服器："
echo "   uv run esp32-ai-studio-server"
echo "   然後打開瀏覽器前往 http://127.0.0.1:8000"
echo "   （首次使用請點右上角「⚙️ 設定 API Key」填入您的 OpenAI API Key）"
