"""Tests for the HTTP API (FastAPI TestClient; no real server or network)."""

from __future__ import annotations

import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from esp32_ai_studio.config.settings import AppConfig
from esp32_ai_studio.entrypoints.http.app import create_app
from esp32_ai_studio.entrypoints.http.middleware import safe_resolve_under


class ApiTest(unittest.TestCase):
    """Behaviour of the HTTP endpoints."""

    def setUp(self) -> None:
        """Create a client for an app with a test config."""
        self.client = TestClient(
            create_app(AppConfig(app_env="test")),
            base_url="http://127.0.0.1:8000",
        )

    def test_health(self) -> None:
        """`/health` reports ok and the environment."""
        self.assertEqual(self.client.get("/health").json(), {"status": "ok", "environment": "test"})

    def test_greeting(self) -> None:
        """`POST /greetings` returns the greeting."""
        res = self.client.post("/greetings", json={"user_name": "Ann"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["message"], "Hello, Ann!")

    def test_invalid_body_is_rejected(self) -> None:
        """An empty name fails validation with 422."""
        self.assertEqual(self.client.post("/greetings", json={"user_name": ""}).status_code, 422)

    def test_only_local_requests(self) -> None:
        """Foreign Host and foreign web pages are refused; Open WebUI's origin is allowed (CORS)."""
        foreign_host = self.client.get("/health", headers={"Host": "evil.example"})
        self.assertEqual(foreign_host.status_code, 403)
        body = {"user_name": "Ann"}
        foreign_page = self.client.post("/greetings", json=body, headers={"Origin": "http://evil.test"})
        self.assertEqual(foreign_page.status_code, 403)
        res = self.client.post("/greetings", json=body, headers={"Origin": "http://127.0.0.1:8080"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "http://127.0.0.1:8080")

    def test_openapi_names_tools_for_ai(self) -> None:
        """`/openapi.json` names each operation after its function (what Open WebUI shows as tool names)."""
        spec = self.client.get("/openapi.json").json()
        ids = {op["operationId"] for path in spec["paths"].values() for op in path.values()}
        self.assertIn("greet", ids)
        self.assertIn("health", ids)

    def test_requests_are_logged_with_request_id(self) -> None:
        """Each request gets an `X-Request-ID` (kept when sent) and one access log line."""
        with self.assertLogs("esp32_ai_studio.entrypoints.http.middleware", level="INFO") as logs:
            res = self.client.get("/health", headers={"X-Request-ID": "trace-1"})
        self.assertEqual(res.headers["X-Request-ID"], "trace-1")
        self.assertIn("GET /health -> 200", logs.output[0])

    def test_safe_resolve_under_blocks_traversal(self) -> None:
        """Download paths escaping their base directory via `..` are rejected."""
        base = Path(__file__).resolve().parent
        self.assertEqual(safe_resolve_under(base, "test_api.py"), base / "test_api.py")
        with self.assertRaises(ValueError):
            safe_resolve_under(base, "../pyproject.toml")


if __name__ == "__main__":
    unittest.main()
