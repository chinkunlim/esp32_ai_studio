"""OpenAI ChatGPT API adapter for generating ESP32 MicroPython code.

Enforces the curated model allowlist and budget guard before making any HTTP call.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from esp32_ai_studio.domain.models import (
    EZ_START_KIT_PINOUT,
    MODEL_CATALOG,
    GenerateCodeRequest,
    GenerateCodeResult,
    ModelOption,
)

logger = logging.getLogger(__name__)
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_MODELS_URL = "https://api.openai.com/v1/models"
MAX_COMPLETION_TOKENS = 2500


class ModelNotAllowedError(ValueError):
    """Raised when a requested model is blocked or requires unlocking expensive models."""


class OpenAIGenerationError(RuntimeError):
    """Raised when the OpenAI API returns an error or invalid payload."""


def validate_model_choice(model_id: str, allow_expensive: bool) -> ModelOption:
    """Validate that `model_id` is in the curated catalog and allowed by budget settings.

    Args:
        model_id: Requested OpenAI model ID.
        allow_expensive: Whether `standard` tier models are permitted.

    Returns:
        The matching `ModelOption`.

    Raises:
        ModelNotAllowedError: If the model is unknown, blocked, or too expensive for budget mode.
    """
    cleaned = model_id.strip()
    catalog_map = {item.id: item for item in MODEL_CATALOG}
    option = catalog_map.get(cleaned)
    if option is None:
        raise ModelNotAllowedError(f"模型 '{cleaned}' 不在安全允許清單中（已封鎖高價或未知模型）。")
    if option.tier != "budget" and not allow_expensive:
        raise ModelNotAllowedError(f"模型 '{cleaned}' 屬於較高價的進階模型，請先關閉「省錢保護模式」再使用。")
    return option


def estimate_cost_usd(option: ModelOption, prompt_tokens: int, completion_tokens: int) -> float:
    """Compute estimated USD cost for a single completion.

    Args:
        option: Selected model pricing metadata.
        prompt_tokens: Number of input tokens.
        completion_tokens: Number of output tokens.

    Returns:
        Estimated cost in USD rounded to 6 decimal places.
    """
    total_usd = prompt_tokens * option.input_cost_per_1m + completion_tokens * option.output_cost_per_1m
    return round(total_usd / 1_000_000, 6)


def build_system_prompt() -> str:
    """Build the MicroPython system prompt with CIRCUS Pi EZ Start Kit+ hardware pinouts.

    Returns:
        System instruction string for the LLM.
    """
    pin_lines = "\n".join(
        f"- {p.component} ({p.board_label}): {p.gpio} — {p.notes}" for p in EZ_START_KIT_PINOUT
    )
    return (
        "你是一位專精於 ESP32 (ESP-32S) 與 MicroPython 的嵌入式系統工程師。\n"
        "使用者手上的開發板是 **CIRCUS Pi EZ Start Kit+ (ESP32)**，板載元件與 GPIO 腳位對應如下：\n"
        f"{pin_lines}\n\n"
        "撰寫 MicroPython 程式碼時請嚴格遵守以下規則：\n"
        "1. 只輸出可以直接存成 `main.py` 在 ESP32 上執行的完整 MicroPython 程式碼，不要包含多餘的解說文字；"
        "如果需要註解，請寫在 Python `#` 註解中（使用繁體中文或英文皆可）。\n"
        "2. 務必使用上述正確的 GPIO 腳位編號。\n"
        "3. 若使用類比輸入（可變電阻 GPIO34、光感測器 GPIO39），請設定 `adc.atten(ADC.ATTN_11DB)`。\n"
        "4. 若使用 OLED（I2C SSD1306），請使用 `from machine import Pin, SoftI2C` 與 `import ssd1306`，"
        "並初始化 `i2c = SoftI2C(scl=Pin(22), sda=Pin(21))` 與 `oled = ssd1306.SSD1306_I2C(128, 64, i2c)`。\n"
        "5. 若使用 DHT11（GPIO15），呼叫 `d.measure()` 時請加上 `try...except OSError:` "
        "保護與適當延遲（至少 1 秒），避免偶發讀取失敗導致程式當機。\n"
        "6. 主迴圈中請使用 `time.sleep_ms(...)` 或 `time.sleep(...)` "
        "避免 CPU 滿載；程式開頭加上簡短 `print(...)` 方便序列埠除錯。\n"
        "7. **必須寫清楚文件與備註**：\n"
        '   - 檔案開頭加上模組 docstring（`"""..."""`），說明程式用途與使用到的 GPIO 腳位。\n'
        "   - 將功能適度拆成函式，且**每個函式/類別都必須有完整的 Google 風格 docstring**，"
        "包含功能描述、`Args:`（說明每個參數意義與型態）與 `Returns:`（說明回傳值）。\n"
        "   - 關鍵硬體控制或邏輯旁加上簡潔的 `#` 行內註解（繁體中文），方便閱讀與後續修改。\n"
    )


def extract_python_code(raw_text: str) -> str:
    """Extract clean Python source code from an LLM response.

    Args:
        raw_text: Raw text returned by the model.

    Returns:
        Stripped Python source code without surrounding Markdown code fences.
    """
    text = raw_text.strip()
    fence_match = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip() + "\n"
    return text + "\n" if text else ""


def parse_openai_response(payload: dict[str, Any], option: ModelOption) -> GenerateCodeResult:
    """Parse OpenAI Chat Completions JSON response into `GenerateCodeResult`.

    Args:
        payload: Parsed JSON response from OpenAI.
        option: Validated model option used for cost calculation.

    Returns:
        Structured `GenerateCodeResult`.

    Raises:
        OpenAIGenerationError: If choices or message content are missing.
    """
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise OpenAIGenerationError("OpenAI 回傳格式異常：缺少 choices。")
    message = choices[0].get("message", {})
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise OpenAIGenerationError("OpenAI 未回傳任何程式碼內容。")

    code = extract_python_code(content)
    usage = payload.get("usage", {})
    prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
    completion_tokens = int(usage.get("completion_tokens", 0) or 0)
    uses_oled = bool(re.search(r"(?:^|\n)\s*(?:import|from)\s+ssd1306\b", code))

    return GenerateCodeResult(
        code=code,
        model=option.id,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        estimated_cost_usd=estimate_cost_usd(option, prompt_tokens, completion_tokens),
        uses_oled=uses_oled,
    )


def build_user_message(request: GenerateCodeRequest) -> str:
    """Construct the user prompt, including current code and/or error traceback when refining.

    Args:
        request: Code generation, refinement, or repair request.

    Returns:
        Formatted user message string.
    """
    parts: list[str] = []
    if request.current_code.strip():
        parts.append(
            "請根據以下「修正 / 調整要求」，直接修改目前的 MicroPython 程式碼，"
            "並輸出完整可直接執行的新版 `main.py`（保留原本正常運作的部分）："
        )
        parts.append(f"修正 / 調整要求：\n{request.prompt.strip()}")
        parts.append(f"目前的程式碼：\n```python\n{request.current_code.strip()}\n```")
    else:
        parts.append(f"功能需求：\n{request.prompt.strip()}")

    if request.error_context.strip():
        parts.append(
            f"ESP32 執行時發生以下序列埠錯誤，請一併修正：\n```\n{request.error_context.strip()}\n```"
        )
    return "\n\n".join(parts)


def _build_chat_body(option: ModelOption, request: GenerateCodeRequest) -> dict[str, Any]:
    """Build the OpenAI Chat Completions JSON request body for `option`.

    Args:
        option: Validated target model option.
        request: Code generation or refinement request.

    Returns:
        JSON-serializable payload dict.
    """
    body: dict[str, Any] = {
        "model": option.id,
        "messages": [
            {"role": "system", "content": build_system_prompt()},
            {"role": "user", "content": build_user_message(request)},
        ],
    }
    if option.id.startswith(("gpt-5", "o3", "o4")):
        body["max_completion_tokens"] = 6000
        body["reasoning_effort"] = "low"
    else:
        body["temperature"] = 0.2
        body["max_tokens"] = MAX_COMPLETION_TOKENS
    return body


def _extract_error_detail(response: httpx.Response) -> str:
    """Extract a readable error message from an OpenAI error response.

    Args:
        response: Failed HTTP response.

    Returns:
        Error detail string.
    """
    try:
        err_json = response.json()
        return str(err_json.get("error", {}).get("message", response.text))
    except ValueError:
        return response.text


class OpenAICodegenAdapter:
    """HTTP adapter for OpenAI Chat Completions API."""

    def __init__(self, endpoint: str = OPENAI_CHAT_URL, transport: httpx.BaseTransport | None = None) -> None:
        """Initialize the adapter.

        Args:
            endpoint: OpenAI chat completions URL.
            transport: Optional httpx transport for offline unit tests.
        """
        self._endpoint = endpoint
        self._transport = transport

    def generate(self, request: GenerateCodeRequest, timeout_seconds: int = 30) -> GenerateCodeResult:
        """Generate MicroPython code via OpenAI API.

        Args:
            request: Validated generation request.
            timeout_seconds: HTTP request timeout.

        Returns:
            Generated code and token usage metrics.

        Raises:
            ModelNotAllowedError: If model selection violates budget policy.
            OpenAIGenerationError: If API key is empty or OpenAI returns an error.
        """
        api_key = request.api_key.strip()
        if not api_key:
            raise OpenAIGenerationError("請先輸入您的 OpenAI API Key。")

        option = validate_model_choice(request.model, request.allow_expensive)
        body = _build_chat_body(option, request)
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=timeout_seconds, transport=self._transport) as client:
                response = client.post(self._endpoint, json=body, headers=headers)
        except httpx.HTTPError as exc:
            logger.warning("openai request failed: %s", exc)
            raise OpenAIGenerationError(f"連線 OpenAI API 失敗：{exc}") from exc

        if response.status_code >= 400:
            raise OpenAIGenerationError(
                f"OpenAI API 錯誤 ({response.status_code})：{_extract_error_detail(response)}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise OpenAIGenerationError("OpenAI 回傳非 JSON 格式回應。") from exc

        return parse_openai_response(payload, option)

    def test_connection(self, api_key: str, timeout_seconds: int = 10) -> tuple[bool, str]:
        """Verify OpenAI API key validity using `GET /v1/models` (zero token cost).

        Args:
            api_key: OpenAI API key to verify.
            timeout_seconds: HTTP request timeout.

        Returns:
            Tuple of `(ok, message)`.
        """
        cleaned = api_key.strip()
        if not cleaned:
            return False, "尚未設定 OpenAI API Key。"
        headers = {"Authorization": f"Bearer {cleaned}"}
        try:
            with httpx.Client(timeout=timeout_seconds, transport=self._transport) as client:
                response = client.get(OPENAI_MODELS_URL, headers=headers)
        except httpx.HTTPError as exc:
            return False, f"連線 OpenAI API 失敗：{exc}"

        if response.status_code == 401:
            return False, "API Key 無效或已過期 (401 Unauthorized)。"
        if response.status_code >= 400:
            return False, f"OpenAI API 回應錯誤 ({response.status_code})。"

        return True, "ChatGPT API 連線成功！金鑰驗證通過（本次測試未消耗任何 Token）。"
