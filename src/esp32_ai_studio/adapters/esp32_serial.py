"""ESP32 serial port discovery, MicroPython upload (`mpremote`), and serial monitor adapter."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import serial
import serial.tools.list_ports

from esp32_ai_studio.adapters.esp32_hardware import (
    DIAG_SCRIPT,
    FIRMWARE_DIR,
    build_input_poll_script,
    build_output_test_script,
    format_output_test_result,
    parse_hardware_check_stdout,
    parse_input_snapshot,
    run_mpremote_script,
)
from esp32_ai_studio.domain.models import (
    Esp32ProbeResult,
    HardwareCheckResult,
    InputSnapshotResult,
    OutputTestResult,
    SerialPortInfo,
    SerialReadResult,
    UploadResult,
)

logger = logging.getLogger(__name__)
USB_PORT_KEYWORDS = ("usb", "cp210", "ch340", "ch910", "slab", "uart", "esp32", "wch")
IGNORED_PORT_KEYWORDS = ("bluetooth", "debug-console", "wlan-debug")


def find_mpremote_bin() -> str | None:
    """Locate the `mpremote` executable on PATH or common user bin locations.

    Returns:
        Path to `mpremote` executable, or `None` if not found.
    """
    found = shutil.which("mpremote")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "mpremote"
    return str(fallback) if fallback.is_file() else None


def code_requires_ssd1306(code: str) -> bool:
    """Check whether MicroPython source imports `ssd1306`.

    Args:
        code: MicroPython source code.

    Returns:
        `True` if `ssd1306` is imported.
    """
    return bool(re.search(r"(?:^|\n)\s*(?:import|from)\s+ssd1306\b", code))


def list_serial_ports() -> list[SerialPortInfo]:
    """List available serial ports on the host, prioritizing likely ESP32 USB ports.

    Returns:
        Sorted list of `SerialPortInfo`.
    """
    ports: list[SerialPortInfo] = []
    for port in serial.tools.list_ports.comports():
        device = port.device or ""
        desc = port.description or device
        lowered = f"{device} {desc}".lower()
        if any(ignored in lowered for ignored in IGNORED_PORT_KEYWORDS):
            continue
        is_usb = any(kw in lowered for kw in USB_PORT_KEYWORDS)
        ports.append(SerialPortInfo(device=device, description=desc, is_likely_esp32=is_usb))
    ports.sort(key=lambda p: (not p.is_likely_esp32, p.device))
    return ports


class Esp32SerialAdapter:
    """Adapter for uploading MicroPython code and interacting with ESP32 over USB serial."""

    def list_ports(self) -> list[SerialPortInfo]:
        """List available serial ports on the host.

        Returns:
            Sorted list of `SerialPortInfo`.
        """
        return list_serial_ports()

    def upload_code(self, port: str, code: str, timeout_seconds: int = 25) -> UploadResult:
        """Upload `main.py` (and `ssd1306.py` if needed) to ESP32 via `mpremote`, then soft-reset.

        Args:
            port: Target serial port device path.
            code: MicroPython source code.
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `UploadResult` with success status, uploaded filenames, and log output.
        """
        cleaned_port = port.strip()
        if not cleaned_port:
            return UploadResult(success=False, port="", uploaded_files=(), log="請先選擇 ESP32 序列埠。")
        if not code.strip():
            return UploadResult(success=False, port=cleaned_port, uploaded_files=(), log="程式碼不可為空白。")
        mpremote_bin = find_mpremote_bin()
        if mpremote_bin is None:
            return UploadResult(
                success=False,
                port=cleaned_port,
                uploaded_files=(),
                log="找不到 `mpremote` 指令，請先安裝 `mpremote`。",
            )

        return self._run_upload(mpremote_bin, cleaned_port, code, timeout_seconds)

    def _run_upload(self, mpremote_bin: str, port: str, code: str, timeout_seconds: int) -> UploadResult:
        """Execute `mpremote` copy + reset and capture boot serial output.

        Args:
            mpremote_bin: Path to `mpremote` executable.
            port: Cleaned serial port path.
            code: MicroPython source code.
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `UploadResult`.
        """
        uploaded: list[str] = ["main.py"]
        with tempfile.TemporaryDirectory() as tmp_dir:
            main_file = Path(tmp_dir) / "main.py"
            main_file.write_text(code, encoding="utf-8")
            cmd = [mpremote_bin, "connect", port, "fs", "cp", str(main_file), ":main.py"]
            ssd_driver = FIRMWARE_DIR / "ssd1306.py"
            if code_requires_ssd1306(code) and ssd_driver.is_file():
                cmd.extend(["+", "fs", "cp", str(ssd_driver), ":ssd1306.py"])
                uploaded.append("ssd1306.py")
            cmd.extend(["+", "reset"])
            try:
                proc = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False
                )
            except subprocess.TimeoutExpired:
                logger.warning("upload timed out port=%s", port)
                return UploadResult(
                    success=False,
                    port=port,
                    uploaded_files=(),
                    log=f"上傳逾時（>{timeout_seconds}s）。請確認 ESP32 連線正常。",
                )

        logs = [text.strip() for text in (proc.stdout, proc.stderr) if text.strip()]
        if proc.returncode != 0:
            return UploadResult(
                success=False,
                port=port,
                uploaded_files=(),
                log="\n".join(logs) or f"mpremote 執行失敗 (exit code {proc.returncode})",
            )

        boot_snapshot = self.read_serial_output(port, duration_seconds=1.5)
        if boot_snapshot.output.strip():
            logs.append("--- ESP32 開機輸出 ---\n" + boot_snapshot.output.strip())
        return UploadResult(
            success=True,
            port=port,
            uploaded_files=tuple(uploaded),
            log="\n".join(logs) or "上傳並重啟成功！",
        )

    def read_serial_output(self, port: str, duration_seconds: float = 2.0) -> SerialReadResult:
        """Read available serial output from ESP32 at 115200 baud.

        Args:
            port: Target serial port device path.
            duration_seconds: How long to listen for serial lines.

        Returns:
            `SerialReadResult` containing captured text and error flag.
        """
        cleaned_port = port.strip()
        if not cleaned_port:
            return SerialReadResult(port="", output="尚未選擇序列埠。", has_error=False)

        chunks: list[str] = []
        try:
            with serial.Serial(cleaned_port, baudrate=115200, timeout=0.2) as ser:
                deadline = time.monotonic() + max(0.2, duration_seconds)
                while time.monotonic() < deadline:
                    raw = ser.read(ser.in_waiting or 1)
                    if raw:
                        chunks.append(raw.decode("utf-8", errors="replace"))
        except serial.SerialException as exc:
            logger.warning("serial read error port=%s err=%s", cleaned_port, exc)
            return SerialReadResult(
                port=cleaned_port, output=f"無法讀取序列埠 {cleaned_port}：{exc}", has_error=True
            )

        output = "".join(chunks)
        has_error = "Traceback (most recent call last)" in output or "Error:" in output
        return SerialReadResult(port=cleaned_port, output=output, has_error=has_error)

    def probe_esp32(self, port: str, timeout_seconds: int = 5) -> Esp32ProbeResult:
        """Probe a serial port via `mpremote` to verify MicroPython is responsive.

        Args:
            port: Target serial port device path.
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `Esp32ProbeResult` indicating whether MicroPython responded.
        """
        cleaned_port = port.strip()
        mpremote_bin = find_mpremote_bin()
        if not cleaned_port or mpremote_bin is None:
            msg = "尚未選擇序列埠。" if not cleaned_port else "找不到 mpremote 指令。"
            return Esp32ProbeResult(connected=False, port=cleaned_port, firmware_info="", message=msg)

        cmd = [
            mpremote_bin,
            "connect",
            cleaned_port,
            "exec",
            "import sys; print(sys.platform, sys.implementation.version)",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        except subprocess.TimeoutExpired:
            return Esp32ProbeResult(
                connected=False,
                port=cleaned_port,
                firmware_info="",
                message="連線逾時：請確認 ESP32 已燒錄 MicroPython 且未被其他程式佔用。",
            )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()
            return Esp32ProbeResult(
                connected=False,
                port=cleaned_port,
                firmware_info="",
                message=f"偵測到序列埠，但 MicroPython 無法連線：{err or '無回應'}",
            )
        info = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "MicroPython"
        return Esp32ProbeResult(
            connected=True, port=cleaned_port, firmware_info=info, message=f"已自動連線 ESP32（{info}）"
        )

    def check_ez_start_kit_hardware(self, port: str, timeout_seconds: int = 12) -> HardwareCheckResult:
        """Run a non-destructive MicroPython GPIO & sensor check for EZ Start Kit+ (ESP-32S).

        Args:
            port: Target serial port device path.
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `HardwareCheckResult` with per-peripheral GPIO verification details.
        """
        cleaned_port = port.strip()
        mpremote_bin = find_mpremote_bin()
        if not cleaned_port or mpremote_bin is None:
            msg = "尚未選擇序列埠。" if not cleaned_port else "找不到 mpremote 指令。"
            return HardwareCheckResult(success=False, port=cleaned_port, summary=msg, items=())
        try:
            proc = run_mpremote_script(mpremote_bin, cleaned_port, DIAG_SCRIPT, timeout_seconds)
        except subprocess.TimeoutExpired:
            return HardwareCheckResult(
                success=False, port=cleaned_port, summary="硬體檢查逾時，請確認 ESP32 待機正常。", items=()
            )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()
            return HardwareCheckResult(
                success=False,
                port=cleaned_port,
                summary=f"無法執行硬體檢查：{err or 'mpremote 失敗'}",
                items=(),
            )
        return parse_hardware_check_stdout(cleaned_port, proc.stdout)

    def read_ez_start_kit_inputs(
        self, port: str, include_dht: bool = False, timeout_seconds: int = 5
    ) -> InputSnapshotResult:
        """Read live values from all EZ Start Kit+ input pins.

        Args:
            port: Target serial port device path.
            include_dht: Whether to also measure DHT11.
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `InputSnapshotResult`.
        """
        cleaned_port = port.strip()
        mpremote_bin = find_mpremote_bin()
        if not cleaned_port or mpremote_bin is None:
            msg = "尚未選擇序列埠。" if not cleaned_port else "找不到 mpremote 指令。"
            return InputSnapshotResult(success=False, port=cleaned_port, readings={}, error=msg)
        try:
            proc = run_mpremote_script(
                mpremote_bin, cleaned_port, build_input_poll_script(include_dht), timeout_seconds
            )
        except subprocess.TimeoutExpired:
            return InputSnapshotResult(success=False, port=cleaned_port, readings={}, error="讀取輸入逾時。")
        if proc.returncode != 0:
            return InputSnapshotResult(
                success=False,
                port=cleaned_port,
                readings={},
                error=(proc.stderr or proc.stdout).strip() or "讀取失敗",
            )
        return parse_input_snapshot(cleaned_port, proc.stdout)

    def test_ez_start_kit_output(
        self, port: str, target: str, action: str = "test", timeout_seconds: int = 8
    ) -> OutputTestResult:
        """Trigger a visual or audible output test on EZ Start Kit+.

        Args:
            port: Target serial port device path.
            target: Output key.
            action: Desired action (`on`, `off`, `test`).
            timeout_seconds: Subprocess timeout in seconds.

        Returns:
            `OutputTestResult`.
        """
        cleaned_port = port.strip()
        mpremote_bin = find_mpremote_bin()
        if not cleaned_port or mpremote_bin is None:
            msg = "尚未選擇序列埠。" if not cleaned_port else "找不到 mpremote 指令。"
            return OutputTestResult(
                success=False, port=cleaned_port, target=target, action=action, message=msg
            )
        spec = build_output_test_script(target, action)
        if spec is None:
            return OutputTestResult(
                success=False,
                port=cleaned_port,
                target=target,
                action=action,
                message=f"未知的輸出目標：{target}",
            )
        script, extra, message = spec
        try:
            proc = run_mpremote_script(mpremote_bin, cleaned_port, script, timeout_seconds, extra)
        except subprocess.TimeoutExpired:
            return OutputTestResult(
                success=False, port=cleaned_port, target=target, action=action, message="輸出測試逾時。"
            )
        return format_output_test_result(
            cleaned_port, target, action, message, proc.returncode, (proc.stderr or proc.stdout).strip()
        )
