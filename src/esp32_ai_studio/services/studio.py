"""Service layer orchestrating ESP32 MicroPython generation, port discovery, and upload.

Depends only on `domain` and `config`; external adapters are injected via `Protocol` ports.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from esp32_ai_studio.config.settings import (
    AppConfig,
    mask_api_key,
    read_openai_api_key,
    save_openai_api_key,
)
from esp32_ai_studio.domain.models import (
    EZ_START_KIT_PINOUT,
    MODEL_CATALOG,
    ApiKeyStatus,
    Esp32ProbeResult,
    GenerateCodeRequest,
    GenerateCodeResult,
    HardwareCheckResult,
    InputSnapshotResult,
    ModelOption,
    OutputTestResult,
    PinMapping,
    SavedProgramInfo,
    SaveProgramRequest,
    SerialPortInfo,
    SerialReadResult,
    UploadRequest,
    UploadResult,
)

logger = logging.getLogger(__name__)


class CodegenPort(Protocol):
    """Port interface for LLM MicroPython code generation."""

    def generate(self, request: GenerateCodeRequest, timeout_seconds: int = 30) -> GenerateCodeResult:
        """Generate or refine MicroPython code.

        Args:
            request: Generation request.
            timeout_seconds: HTTP timeout in seconds.
        """

    def test_connection(self, api_key: str, timeout_seconds: int = 10) -> tuple[bool, str]:
        """Verify API key validity without consuming tokens.

        Args:
            api_key: OpenAI API key.
            timeout_seconds: HTTP timeout in seconds.
        """


class Esp32Port(Protocol):
    """Port interface for ESP32 serial discovery, upload, and hardware tests."""

    def list_ports(self) -> list[SerialPortInfo]:
        """List available serial ports."""

    def upload_code(self, port: str, code: str, timeout_seconds: int = 25) -> UploadResult:
        """Upload `main.py` and reset ESP32.

        Args:
            port: Serial device path.
            code: MicroPython source code.
            timeout_seconds: Subprocess timeout in seconds.
        """

    def read_serial_output(self, port: str, duration_seconds: float = 2.0) -> SerialReadResult:
        """Capture serial output from ESP32.

        Args:
            port: Serial device path.
            duration_seconds: Listening window in seconds.
        """

    def probe_esp32(self, port: str, timeout_seconds: int = 5) -> Esp32ProbeResult:
        """Probe MicroPython responsiveness on `port`.

        Args:
            port: Serial device path.
            timeout_seconds: Subprocess timeout in seconds.
        """

    def check_ez_start_kit_hardware(self, port: str, timeout_seconds: int = 12) -> HardwareCheckResult:
        """Run full GPIO & sensor compatibility check.

        Args:
            port: Serial device path.
            timeout_seconds: Subprocess timeout in seconds.
        """

    def read_ez_start_kit_inputs(
        self, port: str, include_dht: bool = False, timeout_seconds: int = 5
    ) -> InputSnapshotResult:
        """Read live input pin values.

        Args:
            port: Serial device path.
            include_dht: Whether to also measure DHT11.
            timeout_seconds: Subprocess timeout in seconds.
        """

    def test_ez_start_kit_output(
        self, port: str, target: str, action: str = "test", timeout_seconds: int = 8
    ) -> OutputTestResult:
        """Trigger an output peripheral test.

        Args:
            port: Serial device path.
            target: Output peripheral key.
            action: Desired action (`on`, `off`, `test`).
            timeout_seconds: Subprocess timeout in seconds.
        """


def get_model_catalog() -> tuple[ModelOption, ...]:
    """Return all curated OpenAI models with pricing and budget tier metadata.

    Returns:
        Tuple of `ModelOption`.
    """
    return MODEL_CATALOG


def get_board_pinout() -> tuple[PinMapping, ...]:
    """Return hardware pin mappings for CIRCUS Pi EZ Start Kit+ (ESP-32S).

    Returns:
        Tuple of `PinMapping`.
    """
    return EZ_START_KIT_PINOUT


def get_api_key_status(config: AppConfig) -> ApiKeyStatus:
    """Return masked status of the OpenAI API key stored in `.env`.

    Args:
        config: Application configuration.

    Returns:
        `ApiKeyStatus` without exposing the raw secret.
    """
    current = read_openai_api_key(config.env_file_path, config.openai_api_key)
    return ApiKeyStatus(
        configured=bool(current),
        masked_key=mask_api_key(current),
        env_file=config.env_file_path.name,
    )


def update_api_key(config: AppConfig, api_key: str) -> ApiKeyStatus:
    """Save or clear the OpenAI API key in `.env`.

    Args:
        config: Application configuration.
        api_key: New API key (empty string clears it).

    Returns:
        Updated `ApiKeyStatus`.
    """
    masked = save_openai_api_key(config.env_file_path, api_key)
    return ApiKeyStatus(
        configured=bool(masked),
        masked_key=masked,
        env_file=config.env_file_path.name,
    )


def test_openai_connection(config: AppConfig, adapter: CodegenPort) -> tuple[bool, str]:
    """Verify the OpenAI API key stored in `.env` without consuming tokens.

    Args:
        config: Application configuration.
        adapter: Codegen adapter implementing `CodegenPort`.

    Returns:
        Tuple of `(ok, message)`.
    """
    current = read_openai_api_key(config.env_file_path, config.openai_api_key)
    return adapter.test_connection(current, timeout_seconds=min(config.timeout_seconds, 15))


def scan_serial_ports(adapter: Esp32Port) -> list[SerialPortInfo]:
    """Scan available host serial ports for ESP32 devices.

    Args:
        adapter: ESP32 serial adapter implementing `Esp32Port`.

    Returns:
        List of `SerialPortInfo`.
    """
    return adapter.list_ports()


def generate_micropython_code(
    request: GenerateCodeRequest,
    config: AppConfig,
    adapter: CodegenPort,
) -> GenerateCodeResult:
    """Generate or fix ESP32 MicroPython code using OpenAI.

    Args:
        request: Generation parameters including user prompt, model, and optional API key.
        config: Application configuration (provides `.env` key fallback and timeout).
        adapter: OpenAI adapter implementing `CodegenPort`.

    Returns:
        `GenerateCodeResult` with clean code and token cost.
    """
    effective_key = request.api_key.strip() or read_openai_api_key(
        config.env_file_path, config.openai_api_key
    )
    resolved_req = replace(request, api_key=effective_key)
    logger.info("generating micropython code model=%s", resolved_req.model)
    return adapter.generate(resolved_req, timeout_seconds=max(config.timeout_seconds, 60))


def upload_micropython_code(request: UploadRequest, adapter: Esp32Port) -> UploadResult:
    """Upload MicroPython code to ESP32 over USB serial.

    Args:
        request: Target port and Python source code.
        adapter: ESP32 adapter implementing `Esp32Port`.

    Returns:
        `UploadResult` with upload status and boot log.
    """
    logger.info("uploading code to port=%s", request.port)
    return adapter.upload_code(request.port, request.code)


def read_esp32_serial(
    port: str,
    adapter: Esp32Port,
    duration_seconds: float = 2.0,
) -> SerialReadResult:
    """Read a snapshot of serial output from the connected ESP32.

    Args:
        port: Serial port device path.
        adapter: ESP32 adapter implementing `Esp32Port`.
        duration_seconds: Listening window in seconds.

    Returns:
        `SerialReadResult` with captured output and error indicator.
    """
    return adapter.read_serial_output(port, duration_seconds=duration_seconds)


def probe_esp32_connection(port: str, adapter: Esp32Port) -> Esp32ProbeResult:
    """Probe a serial port to check if an ESP32 with MicroPython is connected.

    Args:
        port: Serial port device path.
        adapter: ESP32 adapter implementing `Esp32Port`.

    Returns:
        `Esp32ProbeResult` with connection status and firmware details.
    """
    return adapter.probe_esp32(port)


def check_esp32_hardware(port: str, adapter: Esp32Port) -> HardwareCheckResult:
    """Verify connected ESP32 hardware & GPIOs against EZ Start Kit+ pinouts.

    Args:
        port: Serial port device path.
        adapter: ESP32 adapter implementing `Esp32Port`.

    Returns:
        `HardwareCheckResult` with per-peripheral verification status.
    """
    return adapter.check_ez_start_kit_hardware(port)


def read_esp32_inputs(
    port: str,
    adapter: Esp32Port,
    include_dht: bool = False,
) -> InputSnapshotResult:
    """Read live values from all EZ Start Kit+ input pins.

    Args:
        port: Serial port device path.
        adapter: ESP32 adapter implementing `Esp32Port`.
        include_dht: Whether to also poll DHT11 temperature/humidity.

    Returns:
        `InputSnapshotResult` with live input readings.
    """
    return adapter.read_ez_start_kit_inputs(port, include_dht=include_dht)


def run_esp32_output_test(
    port: str,
    target: str,
    adapter: Esp32Port,
    action: str = "test",
) -> OutputTestResult:
    """Trigger an output test on EZ Start Kit+ so the user can visually/audibly verify it.

    Args:
        port: Serial port device path.
        target: Output peripheral key.
        adapter: ESP32 adapter implementing `Esp32Port`.
        action: Action (`on`, `off`, `test`).

    Returns:
        `OutputTestResult` describing the executed output action.
    """
    return adapter.test_ez_start_kit_output(port, target=target, action=action)


def _saved_programs_root(config: AppConfig) -> Path:
    """Return the `DATA_DIR/output/saved_programs` directory, creating it if needed.

    Args:
        config: Application configuration.

    Returns:
        Resolved path to the saved-programs root folder.
    """
    root = (config.output_dir / "saved_programs").resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _slugify_program_name(name: str) -> str:
    """Build a safe folder slug from a human-readable program name.

    Args:
        name: Human-readable program title.

    Returns:
        Safe directory slug with UTC timestamp suffix.
    """
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-_").lower()
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return f"{cleaned[:32]}-{stamp}" if cleaned else f"esp32-{stamp}"


def _read_program_folder(folder: Path) -> SavedProgramInfo | None:
    """Load one saved program folder, returning `None` if `main.py` is missing.

    Args:
        folder: Candidate program directory.

    Returns:
        `SavedProgramInfo` or `None`.
    """
    main_py = folder / "main.py"
    if not folder.is_dir() or not main_py.is_file():
        return None
    meta: dict[str, str] = {}
    meta_path = folder / "metadata.json"
    if meta_path.is_file():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = {str(k): str(v) for k, v in loaded.items()}
        except ValueError:
            logger.warning("invalid metadata.json in %s", folder.name)
    return SavedProgramInfo(
        slug=folder.name,
        name=meta.get("name") or folder.name,
        folder_path=str(folder),
        prompt=meta.get("prompt", ""),
        model=meta.get("model", ""),
        saved_at=meta.get("saved_at", ""),
        code=main_py.read_text(encoding="utf-8"),
    )


def list_saved_programs(config: AppConfig) -> list[SavedProgramInfo]:
    """List all user-saved MicroPython programs in `DATA_DIR/output/saved_programs`.

    Args:
        config: Application configuration.

    Returns:
        List of `SavedProgramInfo` sorted newest-first.
    """
    root = _saved_programs_root(config)
    items = [info for folder in root.iterdir() if (info := _read_program_folder(folder)) is not None]
    items.sort(key=lambda item: item.saved_at or item.slug, reverse=True)
    return items


def save_program_to_folder(config: AppConfig, request: SaveProgramRequest) -> SavedProgramInfo:
    """Save a MicroPython program into its own folder under `DATA_DIR/output/saved_programs`.

    Args:
        config: Application configuration.
        request: Program name, code, prompt, and model metadata.

    Returns:
        `SavedProgramInfo` describing the saved folder and files.

    Raises:
        ValueError: If `name` or `code` is empty.
    """
    cleaned_name = request.name.strip()
    if not cleaned_name:
        raise ValueError("請輸入程式名稱。")
    if not request.code.strip():
        raise ValueError("沒有可保留的程式碼。")

    root = _saved_programs_root(config)
    slug = _slugify_program_name(cleaned_name)
    target_dir = (root / slug).resolve()
    if target_dir.parent != root:
        raise ValueError("不合法的資料夾名稱。")

    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "main.py").write_text(request.code, encoding="utf-8")

    saved_at = datetime.now(UTC).isoformat()
    meta = {
        "name": cleaned_name,
        "prompt": request.prompt.strip(),
        "model": request.model.strip() or "manual",
        "saved_at": saved_at,
    }
    (target_dir / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    logger.info("saved program slug=%s dir=%s", slug, target_dir)
    return SavedProgramInfo(
        slug=slug,
        name=cleaned_name,
        folder_path=str(target_dir),
        prompt=meta["prompt"],
        model=meta["model"],
        saved_at=saved_at,
        code=request.code,
    )


def delete_saved_program(config: AppConfig, slug: str) -> bool:
    """Delete a saved program folder by `slug`.

    Args:
        config: Application configuration.
        slug: Saved program folder name.

    Returns:
        `True` if deleted, `False` if not found or invalid.
    """
    cleaned = slug.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        return False
    root = _saved_programs_root(config)
    target_dir = (root / cleaned).resolve()
    if target_dir.parent != root or not target_dir.is_dir():
        return False
    shutil.rmtree(target_dir)
    logger.info("deleted saved program slug=%s", cleaned)
    return True
