"""Tests for ESP32 MicroPython AI Studio: model cost guards, codegen, and upload."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from esp32_ai_studio.adapters.esp32_serial import Esp32SerialAdapter, code_requires_ssd1306
from esp32_ai_studio.adapters.openai_codegen import (
    ModelNotAllowedError,
    OpenAICodegenAdapter,
    build_system_prompt,
    build_user_message,
    extract_python_code,
    validate_model_choice,
)
from esp32_ai_studio.config.settings import AppConfig
from esp32_ai_studio.domain.models import GenerateCodeRequest, SerialReadResult
from esp32_ai_studio.entrypoints.http.app import create_app


def _test_client() -> TestClient:
    """Create a FastAPI TestClient with file logging disabled."""
    return TestClient(
        create_app(AppConfig(app_env="test", log_to_file=False)),
        base_url="http://127.0.0.1:8000",
    )


class ModelCostGuardTest(unittest.TestCase):
    """Verify model allowlist and budget guard enforcement."""

    def test_budget_models_are_allowed_by_default(self) -> None:
        option = validate_model_choice("gpt-4o-mini", allow_expensive=False)
        self.assertEqual(option.id, "gpt-4o-mini")
        self.assertEqual(option.tier, "budget")

    def test_expensive_model_is_blocked_when_guard_enabled(self) -> None:
        with self.assertRaises(ModelNotAllowedError):
            validate_model_choice("gpt-4o", allow_expensive=False)

    def test_expensive_model_is_allowed_when_guard_disabled(self) -> None:
        option = validate_model_choice("gpt-4o", allow_expensive=True)
        self.assertEqual(option.id, "gpt-4o")

    def test_ultra_expensive_or_unknown_model_is_always_blocked(self) -> None:
        for blocked in ("o1-pro", "o3-pro", "gpt-4.5-preview", "gpt-4"):
            with self.assertRaises(ModelNotAllowedError):
                validate_model_choice(blocked, allow_expensive=True)


class CodegenPromptAndParserTest(unittest.TestCase):
    """Verify EZ Start Kit+ pinout injection and code extraction."""

    def test_system_prompt_contains_ez_start_kit_gpios(self) -> None:
        prompt = build_system_prompt()
        self.assertIn("GPIO15", prompt)  # DHT11
        self.assertIn("GPIO22", prompt)  # OLED SCL
        self.assertIn("GPIO21", prompt)  # OLED SDA
        self.assertIn("GPIO26", prompt)  # NeoPixel
        self.assertIn("GPIO34", prompt)  # Potentiometer
        self.assertIn("docstring", prompt)
        self.assertIn("Args:", prompt)

    def test_extract_python_code_strips_markdown_fences(self) -> None:
        raw = "Here is the code:\n```python\nfrom machine import Pin\nprint('hi')\n```\n"
        self.assertEqual(extract_python_code(raw), "from machine import Pin\nprint('hi')\n")

    def test_openai_adapter_generates_and_calculates_cost(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            self.assertEqual(body["model"], "gpt-4o-mini")
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "```python\nimport ssd1306\nprint('ok')\n```"}}],
                    "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
                },
            )

        adapter = OpenAICodegenAdapter(transport=httpx.MockTransport(handler))
        res = adapter.generate(
            GenerateCodeRequest(
                prompt="Show text on OLED",
                model="gpt-4o-mini",
                api_key="sk-test-123",
                allow_expensive=False,
            )
        )
        self.assertTrue(res.uses_oled)
        self.assertIn("import ssd1306", res.code)
        self.assertGreater(res.estimated_cost_usd, 0.0)

    def test_openai_connection_check_handles_200_and_401(self) -> None:
        ok_adapter = OpenAICodegenAdapter(
            transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={"data": []}))
        )
        ok, msg = ok_adapter.test_connection("sk-valid")
        self.assertTrue(ok)
        self.assertIn("成功", msg)

        bad_adapter = OpenAICodegenAdapter(
            transport=httpx.MockTransport(lambda _req: httpx.Response(401, json={"error": {}}))
        )
        ok2, msg2 = bad_adapter.test_connection("sk-invalid")
        self.assertFalse(ok2)
        self.assertIn("401", msg2)

    def test_build_user_message_includes_current_code_for_refinement(self) -> None:
        msg = build_user_message(
            GenerateCodeRequest(
                prompt="把閃爍間隔改成 0.2 秒",
                model="gpt-4o-mini",
                current_code="print('old')",
            )
        )
        self.assertIn("修正 / 調整要求", msg)
        self.assertIn("print('old')", msg)
        self.assertIn("0.2 秒", msg)


class Esp32UploadTest(unittest.TestCase):
    """Verify mpremote command assembly and ssd1306 auto-bundling."""

    def test_code_requires_ssd1306_detection(self) -> None:
        self.assertTrue(code_requires_ssd1306("import ssd1306\n"))
        self.assertTrue(code_requires_ssd1306("from ssd1306 import SSD1306_I2C\n"))
        self.assertFalse(code_requires_ssd1306("from machine import Pin\n"))

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.subprocess.run")
    def test_upload_includes_ssd1306_when_imported(self, mock_run: MagicMock, _mock_bin: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="cp ok", stderr="")
        adapter = Esp32SerialAdapter()
        with patch.object(
            adapter,
            "read_serial_output",
            return_value=SerialReadResult(port="/dev/cu.usbserial-1", output="ready", has_error=False),
        ):
            res = adapter.upload_code("/dev/cu.usbserial-1", "import ssd1306\nprint('hello')\n")

        self.assertTrue(res.success)
        self.assertEqual(res.uploaded_files, ("main.py", "ssd1306.py"))
        cmd = mock_run.call_args.args[0]
        self.assertIn(":main.py", cmd)
        self.assertIn(":ssd1306.py", cmd)
        self.assertIn("reset", cmd)

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.subprocess.run")
    def test_probe_esp32_reports_connected_on_success(
        self, mock_run: MagicMock, _mock_bin: MagicMock
    ) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="esp32 (1, 24, 0)\n", stderr="")
        res = Esp32SerialAdapter().probe_esp32("/dev/cu.usbserial-0001")
        self.assertTrue(res.connected)
        self.assertIn("esp32", res.firmware_info)
        self.assertIn("已自動連線", res.message)

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.subprocess.run")
    def test_probe_esp32_reports_failure_when_unresponsive(
        self, mock_run: MagicMock, _mock_bin: MagicMock
    ) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="failed to access port")
        res = Esp32SerialAdapter().probe_esp32("/dev/cu.usbserial-0001")
        self.assertFalse(res.connected)
        self.assertIn("無法連線", res.message)

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.run_mpremote_script")
    def test_hardware_check_parses_ez_start_kit_payload(
        self, mock_run: MagicMock, _mock_bin: MagicMock
    ) -> None:
        hw_payload = {
            "oled": {"ok": True, "addrs": ["0x3c"]},
            "dht11": {"ok": True, "t": 25, "h": 60},
            "pot": {"ok": True, "val": 2048},
            "light": {"ok": True, "val": 1500},
            "btn_a": {"ok": True, "val": 1},
            "btn_b": {"ok": True, "val": 1},
            "ir": {"ok": True, "val": 1},
            "buzzer": {"ok": True},
            "led_r": {"ok": True},
            "led_y": {"ok": True},
            "led_g": {"ok": True},
            "relay": {"ok": True},
            "rgb": {"ok": True},
        }
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=f"__HW_CHECK__{json.dumps(hw_payload)}\n",
            stderr="",
        )
        res = Esp32SerialAdapter().check_ez_start_kit_hardware("/dev/cu.usbserial-0001")
        self.assertTrue(res.success)
        self.assertEqual(len(res.items), 13)
        self.assertIn("13/13", res.summary)

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.run_mpremote_script")
    def test_read_inputs_parses_snapshot(self, mock_run: MagicMock, _mock_bin: MagicMock) -> None:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='__IN__{"light": 1200, "pot": 2500, "btn_a": 0, "btn_b": 1, "ir": 1}\n',
            stderr="",
        )
        res = Esp32SerialAdapter().read_ez_start_kit_inputs("/dev/cu.usbserial-0001")
        self.assertTrue(res.success)
        self.assertEqual(res.readings["btn_a"], 0)
        self.assertEqual(res.readings["pot"], 2500)

    @patch("esp32_ai_studio.adapters.esp32_serial.find_mpremote_bin", return_value="/usr/local/bin/mpremote")
    @patch("esp32_ai_studio.adapters.esp32_serial.run_mpremote_script")
    def test_output_test_triggers_led_and_oled(self, mock_run: MagicMock, _mock_bin: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        res_led = Esp32SerialAdapter().test_ez_start_kit_output("/dev/cu.usbserial-0001", "led_r", "on")
        self.assertTrue(res_led.success)
        self.assertIn("紅燈", res_led.message)

        res_oled = Esp32SerialAdapter().test_ez_start_kit_output("/dev/cu.usbserial-0001", "oled", "on")
        self.assertTrue(res_oled.success)
        self.assertIn("OLED", res_oled.message)


class StudioHttpApiTest(unittest.TestCase):
    """Verify HTTP endpoints and Web UI serving."""

    def test_web_ui_served_at_root(self) -> None:
        client = _test_client()
        resp = client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("ESP32 MicroPython AI Studio", resp.text)

    def test_list_models_and_pinout(self) -> None:
        client = _test_client()
        resp = client.get("/api/models")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("EZ Start Kit+", data["board_name"])
        model_ids = [m["id"] for m in data["models"]]
        self.assertIn("gpt-4o-mini", model_ids)
        self.assertTrue(len(data["pinout"]) >= 10)

    def test_generate_endpoint_rejects_expensive_model_in_budget_mode(self) -> None:
        client = _test_client()
        resp = client.post(
            "/api/generate",
            json={
                "prompt": "Blink LED",
                "model": "gpt-4o",
                "api_key": "sk-test",
                "allow_expensive": False,
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("省錢保護模式", resp.json()["detail"])

    def test_ssd1306_driver_file_exists(self) -> None:
        driver_path = Path("firmware/ssd1306.py")
        self.assertTrue(driver_path.is_file())

    def test_settings_api_saves_masks_and_clears_env_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_file = Path(tmp_dir) / ".env"
            client = TestClient(
                create_app(AppConfig(app_env="test", log_to_file=False, env_file_path=env_file)),
                base_url="http://127.0.0.1:8000",
            )
            # Initially unset
            r0 = client.get("/api/settings")
            self.assertEqual(r0.status_code, 200)
            self.assertFalse(r0.json()["configured"])
            self.assertEqual(r0.json()["masked_key"], "")

            # Save key -> persisted to .env and masked in response
            r1 = client.post("/api/settings/api-key", json={"api_key": "dummy-openai-key-123456abcd"})
            self.assertEqual(r1.status_code, 200)
            self.assertTrue(r1.json()["configured"])
            self.assertEqual(r1.json()["masked_key"], "dum••••abcd")
            self.assertNotIn("123456", r1.text)
            self.assertIn("OPENAI_API_KEY=dummy-openai-key-123456abcd", env_file.read_text(encoding="utf-8"))

            # Clear key
            r2 = client.post("/api/settings/api-key", json={"api_key": ""})
            self.assertEqual(r2.status_code, 200)
            self.assertFalse(r2.json()["configured"])
            self.assertEqual(r2.json()["masked_key"], "")

    def test_saved_programs_api_saves_lists_and_deletes_in_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            client = TestClient(
                create_app(AppConfig(app_env="test", log_to_file=False, data_dir=Path(tmp_dir))),
                base_url="http://127.0.0.1:8000",
            )
            r_save = client.post(
                "/api/programs",
                json={
                    "name": "DHT11 OLED Monitor",
                    "code": '"""Monitor."""\nprint("ok")\n',
                    "prompt": "Show DHT11 on OLED",
                    "model": "gpt-4o-mini",
                },
            )
            self.assertEqual(r_save.status_code, 200)
            saved = r_save.json()
            folder = Path(saved["folder_path"])
            self.assertTrue((folder / "main.py").is_file())
            self.assertTrue((folder / "metadata.json").is_file())

            r_list = client.get("/api/programs")
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual(len(r_list.json()), 1)

            r_del = client.delete(f"/api/programs/{saved['slug']}")
            self.assertEqual(r_del.status_code, 200)
            self.assertFalse(folder.exists())
