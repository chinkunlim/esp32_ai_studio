"""MCP server: the same features as the HTTP API, for AI agents.

Agents that can call it (see docs/INTEGRATIONS.md): Claude Code (`.mcp.json`), Claude Desktop,
Antigravity, OpenCode (`opencode.json`), Cursor (`.cursor/mcp.json`), VS Code (`.vscode/mcp.json`)
and Open WebUI. Two ways to reach it:
  - stdio: `uv run esp32-ai-studio-mcp` — the agent starts it by itself (nothing needs to be running);
  - Streamable HTTP: `http://127.0.0.1:<HTTP_PORT>/mcp` on the web server (`uv run esp32-ai-studio-server`).

Every tool calls the services layer, exactly like the HTTP routes, so the page, the API and the
agents always agree. Tools that change or delete data must take `confirm: bool` and refuse
without it (least privilege: a person approves writes).
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import BaseRoute

from esp32_ai_studio.adapters.esp32_serial import Esp32SerialAdapter
from esp32_ai_studio.adapters.openai_codegen import OpenAICodegenAdapter
from esp32_ai_studio.config.logging_setup import setup_logging
from esp32_ai_studio.config.settings import AppConfig, load_config
from esp32_ai_studio.domain.models import (
    GenerateCodeRequest,
    GreetingRequest,
    SaveProgramRequest,
    UploadRequest,
)
from esp32_ai_studio.services.greeting import create_greeting
from esp32_ai_studio.services.studio import (
    check_esp32_hardware,
    generate_micropython_code,
    get_model_catalog,
    save_program_to_folder,
    scan_serial_ports,
    upload_micropython_code,
)

logger = logging.getLogger(__name__)
INSTRUCTIONS = (
    "Tools of the esp32_ai_studio project. Read-only tools can be called freely; tools with a `confirm` "
    "argument change data and need the user's approval first."
)


def build_mcp_server(config: AppConfig) -> MCPServer[Any]:
    """Create the MCP server with this project's tools.

    Args:
        config: Application settings.

    Returns:
        The MCP server (run it over stdio, or mount `mcp_http_routes()` into the web app).
    """
    server: MCPServer[Any] = MCPServer("esp32_ai_studio", instructions=INSTRUCTIONS, version="0.1.0")

    @server.tool()
    def greet(user_name: str) -> str:
        """Create a greeting for a user (example tool: replace it with the project's own features).

        Args:
            user_name: Name to greet.

        Returns:
            The greeting text.
        """
        logger.info("mcp tool greet")
        return create_greeting(GreetingRequest(user_name=user_name), config).message

    _register_mcp_read_tools(server, config)
    _register_mcp_write_tools(server, config)
    return server


def _register_mcp_read_tools(server: MCPServer[Any], config: AppConfig) -> None:
    """Register read-only and code-generation MCP tools.

    Args:
        server: Target MCP server instance.
        config: Application settings.
    """
    codegen = OpenAICodegenAdapter()
    esp32 = Esp32SerialAdapter()

    @server.tool()
    def list_esp32_models() -> list[dict[str, object]]:
        """List curated OpenAI models and their pricing tiers."""
        return [
            {"id": m.id, "label": m.label, "tier": m.tier, "is_default": m.is_default}
            for m in get_model_catalog()
        ]

    @server.tool()
    def list_esp32_ports() -> list[dict[str, object]]:
        """Scan host USB serial ports for connected ESP32 boards."""
        return [
            {"device": p.device, "description": p.description, "is_likely_esp32": p.is_likely_esp32}
            for p in scan_serial_ports(esp32)
        ]

    @server.tool()
    def check_esp32_gpio(port: str) -> dict[str, object]:
        """Verify connected ESP32 GPIOs against EZ Start Kit+ pinouts.

        Args:
            port: Serial port path (e.g. `/dev/cu.usbserial-310`).

        Returns:
            Summary and per-peripheral check results.
        """
        res = check_esp32_hardware(port, esp32)
        return {
            "success": res.success,
            "summary": res.summary,
            "items": [{"gpio": i.gpio, "status": i.status, "detail": i.detail} for i in res.items],
        }

    @server.tool()
    def generate_esp32_code(prompt: str, model: str = "gpt-4o-mini") -> dict[str, object]:
        """Generate EZ Start Kit+ MicroPython code using the `.env` OpenAI API key.

        Args:
            prompt: Natural-language feature description.
            model: OpenAI model ID (defaults to `gpt-4o-mini`).

        Returns:
            Generated `main.py` code and token cost.
        """
        res = generate_micropython_code(GenerateCodeRequest(prompt=prompt, model=model), config, codegen)
        return {"code": res.code, "model": res.model, "estimated_cost_usd": res.estimated_cost_usd}


def _register_mcp_write_tools(server: MCPServer[Any], config: AppConfig) -> None:
    """Register mutating MCP tools that require `confirm=True`.

    Args:
        server: Target MCP server instance.
        config: Application settings.
    """
    esp32 = Esp32SerialAdapter()

    @server.tool()
    def upload_esp32_code(port: str, code: str, confirm: bool = False) -> dict[str, object]:
        """Upload MicroPython code to ESP32 (requires `confirm=True`).

        Args:
            port: Serial port path.
            code: MicroPython source code (`main.py`).
            confirm: Must be `True` to flash the board.

        Returns:
            Upload status and boot output.
        """
        if not confirm:
            return {"success": False, "error": "Confirmation required: pass confirm=True to upload to ESP32."}
        res = upload_micropython_code(UploadRequest(port=port, code=code), esp32)
        return {"success": res.success, "uploaded_files": list(res.uploaded_files), "log": res.log}

    @server.tool()
    def save_esp32_program(
        name: str, code: str, prompt: str = "", confirm: bool = False
    ) -> dict[str, object]:
        """Save a MicroPython program into `DATA_DIR/output/saved_programs/` (requires `confirm=True`).

        Args:
            name: Program title.
            code: MicroPython source code.
            prompt: Optional feature prompt.
            confirm: Must be `True` to write to disk.

        Returns:
            Saved folder path and slug.
        """
        if not confirm:
            return {"saved": False, "error": "Confirmation required: pass confirm=True to save program."}
        saved = save_program_to_folder(
            config, SaveProgramRequest(name=name, code=code, prompt=prompt, model="mcp")
        )
        return {"saved": True, "slug": saved.slug, "folder_path": saved.folder_path}


def mcp_http_routes(server: MCPServer[Any], config: AppConfig) -> list[BaseRoute]:
    """Routes that serve the MCP server at `/mcp` inside the FastAPI app (Streamable HTTP).

    Args:
        server: Server from `build_mcp_server()`.
        config: Application settings (extra hosts and browser origins that may connect).

    Returns:
        Routes to append to the app (before any catch-all static mount).
    """
    hosts = ["127.0.0.1", "localhost", *config.http_allowed_hosts]
    security = TransportSecuritySettings(
        allowed_hosts=[*hosts, *(f"{h}:*" for h in hosts)],
        allowed_origins=["http://127.0.0.1:*", "http://localhost:*", *config.http_allowed_origins],
    )
    return list(server.streamable_http_app(streamable_http_path="/mcp", transport_security=security).routes)


def mcp_lifespan(server: MCPServer[Any]) -> Callable[[FastAPI], contextlib.AbstractAsyncContextManager[None]]:
    """FastAPI lifespan that runs the MCP session manager while the web server is up.

    Args:
        server: Server whose HTTP routes are mounted.

    Returns:
        The lifespan function for `FastAPI(lifespan=...)`.
    """

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Start and stop the MCP sessions together with the app.

        Args:
            _app: The FastAPI application (unused).

        Yields:
            Control while the app is running.
        """
        async with server.session_manager.run():
            yield

    return lifespan


def main() -> None:
    """Run the MCP server over stdio (`uv run esp32-ai-studio-mcp`).

    Logs go to stderr / DATA_DIR, never stdout.
    """
    config = load_config()
    setup_logging(config.log_level, config.logs_dir if config.log_to_file else None)
    logger.info("mcp stdio server starting env=%s", config.app_env)
    build_mcp_server(config).run("stdio")


if __name__ == "__main__":
    main()
