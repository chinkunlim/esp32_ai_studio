# ISSUE-001：GPT-5/o3 models returned empty content when max_completion_tokens=2500 was exhausted by reasoning

- **狀態**：🟢 已解決 (Resolved)
- **發現日期**：2026-12-08
- **Agent**：`Antigravity`
- **任務**：`-`

## 1. 現象

在網頁選用 `gpt-5` / `o3` 系列模型產生 MicroPython 程式碼時，OpenAI API 回傳 `HTTP 200 OK`，但網頁顯示「產生失敗」，後端回傳 `502 Bad Gateway`。

- **錯誤訊息**：`POST /api/generate -> 502`（`OpenAI 未回傳任何程式碼內容。`）
- **重現步驟**：選取 `gpt-5-nano` / `gpt-5` 等推理模型後點擊「✨ AI 產生新程式」。
- **影響範圍**：所有 `gpt-5*` 與 `o3*` 推理模型。

## 2. 根本原因

`gpt-5*` 與 `o3*` 模型的 `max_completion_tokens` 同時計算內部 reasoning tokens 與最終輸出 content tokens。預設 `2500` 上限與預設 `reasoning_effort` 下，模型將所有額度消耗於思考階段，導致 `choices[0].message.content` 為空字串。

## 3. 修正或規避方式

在 `src/esp32_ai_studio/adapters/openai_codegen.py` 的 `_build_chat_body` 中，針對 `gpt-5*`、`o3*`、`o4*` 模型設定 `reasoning_effort = "low"` 並將 `max_completion_tokens` 提高至 `6000`；同時將 `generate_micropython_code` HTTP 逾時延長至 `60` 秒。

## 4. 防回歸

- `tests/test_studio.py` 覆蓋 `_build_chat_body` 與 `OpenAICodegenAdapter.generate`，並已於本機實測 `gpt-5-nano`（`reasoning_effort="low"`）成功回傳 MicroPython 程式碼。
