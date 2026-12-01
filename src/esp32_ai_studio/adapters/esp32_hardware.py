"""EZ Start Kit+ hardware diagnostics, live input polling, and output test scripts."""

from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from esp32_ai_studio.domain.models import (
    HardwareCheckItem,
    HardwareCheckResult,
    InputSnapshotResult,
    OutputTestResult,
)

logger = logging.getLogger(__name__)
FIRMWARE_DIR = Path(__file__).resolve().parents[3] / "firmware"

DIAG_SCRIPT = (
    "import json, time\n"
    "from machine import Pin, ADC, I2C, SoftI2C\n"
    "import dht\n"
    "res = {}\n"
    "try:\n"
    "    time.sleep_ms(50)\n"
    "    i2c = SoftI2C(scl=Pin(22), sda=Pin(21), freq=100000)\n"
    "    raw_addrs = i2c.scan() or I2C(0, scl=Pin(22), sda=Pin(21), freq=100000).scan()\n"
    "    addrs = [hex(a) for a in raw_addrs]\n"
    "    res['oled'] = {'ok': '0x3c' in addrs or '0x3d' in addrs, 'addrs': addrs}\n"
    "except Exception as e:\n"
    "    res['oled'] = {'ok': False, 'err': str(e)}\n"
    "try:\n"
    "    d = dht.DHT11(Pin(15)); d.measure()\n"
    "    res['dht11'] = {'ok': True, 't': d.temperature(), 'h': d.humidity()}\n"
    "except Exception as e:\n"
    "    res['dht11'] = {'ok': False, 'err': str(e)}\n"
    "for name, gp in (('pot', 34), ('light', 39)):\n"
    "    try:\n"
    "        a = ADC(Pin(gp)); a.atten(ADC.ATTN_11DB)\n"
    "        res[name] = {'ok': True, 'val': a.read()}\n"
    "    except Exception as e:\n"
    "        res[name] = {'ok': False, 'err': str(e)}\n"
    "for name, gp, pull in (('btn_a', 5, Pin.PULL_UP), ('btn_b', 36, None), ('ir', 33, None)):\n"
    "    try:\n"
    "        p = Pin(gp, Pin.IN, pull) if pull is not None else Pin(gp, Pin.IN)\n"
    "        res[name] = {'ok': True, 'val': p.value()}\n"
    "    except Exception as e:\n"
    "        res[name] = {'ok': False, 'err': str(e)}\n"
    "outs = (('buzzer', 14), ('led_r', 16), ('led_y', 12), ('led_g', 13), ('relay', 25), ('rgb', 26))\n"
    "for name, gp in outs:\n"
    "    try:\n"
    "        Pin(gp, Pin.IN); res[name] = {'ok': True}\n"
    "    except Exception as e:\n"
    "        res[name] = {'ok': False, 'err': str(e)}\n"
    "print('__HW_CHECK__' + json.dumps(res))\n"
)


def run_mpremote_script(
    mpremote_bin: str,
    port: str,
    script: str,
    timeout_seconds: int,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Write `script` to a temp `.py` file and run it on `port` via `mpremote`.

    Args:
        mpremote_bin: Path to `mpremote` executable.
        port: Serial port device path.
        script: MicroPython source code to execute.
        timeout_seconds: Subprocess timeout in seconds.
        extra_args: Optional extra `mpremote` arguments inserted before `run`.

    Returns:
        Completed subprocess result.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        script_path = Path(tmp_dir) / "_studio_cmd.py"
        script_path.write_text(script, encoding="utf-8")
        cmd = [mpremote_bin, "connect", port, *(extra_args or []), "run", str(script_path)]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)


def _extract_marked_json(stdout: str, marker: str) -> dict[str, Any] | None:
    """Extract a JSON dict prefixed by `marker` from stdout lines.

    Args:
        stdout: Captured stdout text.
        marker: Prefix marker string.

    Returns:
        Parsed JSON dict, or `None` if not found or invalid.
    """
    for line in stdout.splitlines():
        if marker not in line:
            continue
        raw_json = line.split(marker, 1)[1].strip()
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            continue
    return None


def _build_oled_and_dht_items(payload: dict[str, Any]) -> list[HardwareCheckItem]:
    """Build hardware check items for OLED and DHT11.

    Args:
        payload: Raw JSON dictionary from ESP32 diagnostic script.

    Returns:
        Two-element list of `HardwareCheckItem`.
    """
    oled = payload.get("oled", {})
    addrs = oled.get("addrs", [])
    oled_detail = f"I2C 掃描位址: {', '.join(addrs)}" if addrs else (oled.get("err") or "未掃描到 0x3C OLED")
    dht11 = payload.get("dht11", {})
    dht_detail = (
        f"溫度 {dht11.get('t')}°C / 濕度 {dht11.get('h')}%"
        if dht11.get("ok")
        else f"讀取失敗 ({dht11.get('err', 'timeout')})"
    )
    return [
        HardwareCheckItem(
            board_label="IO17 / IO18",
            gpio="SCL: GPIO22, SDA: GPIO21",
            component="OLED 顯示器 (I2C SSD1306)",
            status="ok" if oled.get("ok") else "warn",
            detail=oled_detail,
        ),
        HardwareCheckItem(
            board_label="IO7",
            gpio="GPIO15",
            component="溫濕度感測器 (DHT11)",
            status="ok" if dht11.get("ok") else "warn",
            detail=dht_detail,
        ),
    ]


def interpret_hardware_payload(port: str, payload: dict[str, Any]) -> HardwareCheckResult:
    """Convert raw ESP32 diagnostic JSON into structured `HardwareCheckResult`.

    Args:
        port: Target serial port device path.
        payload: Parsed diagnostic JSON from ESP32.

    Returns:
        Structured `HardwareCheckResult`.
    """
    items = _build_oled_and_dht_items(payload)
    for key, label, gpio, comp in (
        ("pot", "IO2", "GPIO34", "可變電阻 (Potentiometer)"),
        ("light", "IO1", "GPIO39", "光感測器 (Light Sensor)"),
    ):
        entry = payload.get(key, {})
        items.append(
            HardwareCheckItem(
                board_label=label,
                gpio=gpio,
                component=comp,
                status="ok" if entry.get("ok") else "error",
                detail=f"ADC 讀值: {entry.get('val')}" if entry.get("ok") else str(entry.get("err", "錯誤")),
            )
        )

    io_specs = (
        ("btn_a", "IO11", "GPIO5", "按鍵 A (Button A)"),
        ("btn_b", "IO15", "GPIO36", "按鍵 B (Button B)"),
        ("ir", "IO3", "GPIO33", "紅外線接收 (IR Receiver)"),
        ("buzzer", "IO0", "GPIO14", "蜂鳴器 (Buzzer)"),
        ("led_r", "IO4", "GPIO16", "紅燈 (Red LED)"),
        ("led_y", "IO5", "GPIO12", "黃燈 (Yellow LED)"),
        ("led_g", "IO6", "GPIO13", "綠燈 (Green LED)"),
        ("relay", "IO13", "GPIO25", "繼電器 (Relay)"),
        ("rgb", "IO16", "GPIO26", "RGB LED (NeoPixel x3)"),
    )
    for key, label, gpio, comp in io_specs:
        entry = payload.get(key, {})
        ok = bool(entry.get("ok"))
        val_txt = f"電位={entry.get('val')}" if "val" in entry else "GPIO 可用"
        items.append(
            HardwareCheckItem(
                board_label=label,
                gpio=gpio,
                component=comp,
                status="ok" if ok else "error",
                detail=val_txt if ok else str(entry.get("err", "GPIO 異常")),
            )
        )

    ok_count = sum(1 for item in items if item.status == "ok")
    matched = all(item.status != "error" for item in items) and (
        bool(payload.get("oled", {}).get("ok")) or bool(payload.get("dht11", {}).get("ok"))
    )
    summary = (
        f"硬體匹配成功：{ok_count}/{len(items)} 項通過（符合 EZ Start Kit+ ESP-32S 腳位）"
        if matched
        else f"部分項目需注意：{ok_count}/{len(items)} 項通過（請檢查感測器或板子型號）"
    )
    return HardwareCheckResult(success=matched, port=port, summary=summary, items=tuple(items))


def build_input_poll_script(include_dht: bool) -> str:
    """Build MicroPython script to sample all EZ Start Kit+ input pins.

    Args:
        include_dht: Whether to also measure DHT11.

    Returns:
        MicroPython source code string.
    """
    dht_block = (
        "try:\n"
        "    d=dht.DHT11(Pin(15)); d.measure()\n"
        "    r['dht11']={'t':d.temperature(),'h':d.humidity()}\n"
        "except Exception:\n"
        "    pass\n"
        if include_dht
        else ""
    )
    return (
        "import json, time\n"
        "from machine import Pin, ADC\n" + ("import dht\n" if include_dht else "") + "r={}\n"
        "a1=ADC(Pin(39)); a1.atten(ADC.ATTN_11DB); r['light']=a1.read()\n"
        "a2=ADC(Pin(34)); a2.atten(ADC.ATTN_11DB); r['pot']=a2.read()\n"
        "ba=Pin(5, Pin.IN, Pin.PULL_UP); bb=Pin(36, Pin.IN); ir=Pin(33, Pin.IN)\n"
        "va=1; vb=1; vi=1\n"
        "for _ in range(25):\n"
        "    if ba.value()==0: va=0\n"
        "    if bb.value()==0: vb=0\n"
        "    if ir.value()==0: vi=0\n"
        "    time.sleep_ms(15)\n"
        "r['btn_a']=va; r['btn_b']=vb; r['ir']=vi\n" + dht_block + "print('__IN__' + json.dumps(r))\n"
    )


def build_output_test_script(target: str, action: str) -> tuple[str, list[str], str] | None:
    """Build MicroPython script, extra `mpremote` args, and message for an output test.

    Args:
        target: Output key (`led_r`, `led_y`, `led_g`, `relay`, `buzzer`, `rgb`, `oled`, `all_off`).
        action: Desired action (`on`, `off`, `test`).

    Returns:
        Tuple of `(script, extra_args, message)`, or `None` if `target` is unknown.
    """
    val = 1 if action == "on" else 0
    pin_map = {"led_r": (16, "紅燈"), "led_y": (12, "黃燈"), "led_g": (13, "綠燈"), "relay": (25, "繼電器")}
    if target in pin_map:
        gp, label = pin_map[target]
        return (
            f"from machine import Pin\nPin({gp}, Pin.OUT).value({val})\n",
            [],
            f"{label} (GPIO{gp}) 已{'開啟' if val else '關閉'}",
        )
    if target == "buzzer":
        script = (
            "import time\nfrom machine import Pin, PWM\n"
            "p = PWM(Pin(14), freq=1046, duty=512)\ntime.sleep_ms(220)\n"
            "p.deinit()\nPin(14, Pin.OUT).value(0)\n"
        )
        return script, [], "蜂鳴器 (GPIO14) 已發出提示音"
    if target == "rgb":
        if action == "off":
            return (
                "import neopixel\nfrom machine import Pin\n"
                "np = neopixel.NeoPixel(Pin(26), 3); np.fill((0, 0, 0)); np.write()\n",
                [],
                "RGB NeoPixel (GPIO26) 已熄滅",
            )
        return (
            "import neopixel\nfrom machine import Pin\n"
            "np = neopixel.NeoPixel(Pin(26), 3)\n"
            "np[0]=(40,0,0); np[1]=(0,40,0); np[2]=(0,0,40); np.write()\n",
            [],
            "RGB NeoPixel (GPIO26) 已點亮紅/綠/藍三色",
        )
    if target == "oled":
        ssd_driver = FIRMWARE_DIR / "ssd1306.py"
        extra = ["fs", "cp", str(ssd_driver), ":ssd1306.py", "+"] if ssd_driver.is_file() else []
        if action == "off":
            return (
                "from machine import Pin, SoftI2C\nimport ssd1306\n"
                "o = ssd1306.SSD1306_I2C(128, 64, SoftI2C(scl=Pin(22), sda=Pin(21), freq=100000))\n"
                "o.fill(0); o.show()\n",
                extra,
                "OLED 畫面已清除",
            )
        return (
            "from machine import Pin, SoftI2C\nimport ssd1306\n"
            "o = ssd1306.SSD1306_I2C(128, 64, SoftI2C(scl=Pin(22), sda=Pin(21), freq=100000))\n"
            "o.fill(0); o.rect(0, 0, 128, 64, 1)\n"
            "o.text('EZ Start Kit+', 12, 16, 1); o.text('OLED Test OK!', 12, 36, 1); o.show()\n",
            extra,
            "OLED 已顯示測試畫面 (EZ Start Kit+ / OLED Test OK!)",
        )
    if target == "all_off":
        return (
            "import neopixel\nfrom machine import Pin\n"
            "for gp in (14, 16, 12, 13, 25):\n    Pin(gp, Pin.OUT).value(0)\n"
            "np = neopixel.NeoPixel(Pin(26), 3); np.fill((0, 0, 0)); np.write()\n",
            [],
            "已關閉所有輸出腳位（LED、繼電器、蜂鳴器、RGB）",
        )
    return None


def parse_input_snapshot(port: str, stdout: str) -> InputSnapshotResult:
    """Parse `__IN__` JSON line from input polling stdout.

    Args:
        port: Target serial port device path.
        stdout: Captured stdout text.

    Returns:
        `InputSnapshotResult`.
    """
    parsed = _extract_marked_json(stdout, "__IN__")
    if parsed is None:
        return InputSnapshotResult(success=False, port=port, readings={}, error="未取得有效輸入資料。")
    return InputSnapshotResult(success=True, port=port, readings=parsed)


def parse_hardware_check_stdout(port: str, stdout: str) -> HardwareCheckResult:
    """Parse `__HW_CHECK__` JSON line from hardware check stdout.

    Args:
        port: Target serial port device path.
        stdout: Captured stdout text.

    Returns:
        `HardwareCheckResult`.
    """
    payload = _extract_marked_json(stdout, "__HW_CHECK__")
    if payload is None:
        return HardwareCheckResult(
            success=False,
            port=port,
            summary="ESP32 未回傳有效的硬體檢查 JSON 資料。",
            items=(),
        )
    return interpret_hardware_payload(port, payload)


def format_output_test_result(
    port: str, target: str, action: str, message: str, returncode: int, stderr: str
) -> OutputTestResult:
    """Format subprocess result into `OutputTestResult`.

    Args:
        port: Target serial port.
        target: Output peripheral key.
        action: Output action.
        message: Success message.
        returncode: Subprocess exit code.
        stderr: Captured stderr/stdout on failure.

    Returns:
        `OutputTestResult`.
    """
    if returncode != 0:
        return OutputTestResult(
            success=False,
            port=port,
            target=target,
            action=action,
            message=f"輸出測試失敗：{stderr or 'mpremote 錯誤'}",
        )
    return OutputTestResult(success=True, port=port, target=target, action=action, message=message)
