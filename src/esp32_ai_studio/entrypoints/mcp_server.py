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

from esp32_ai_studio.config.logging_setup import setup_logging
from esp32_ai_studio.config.settings import AppConfig, load_config
from esp32_ai_studio.domain.models import GreetingRequest
from esp32_ai_studio.services.greeting import create_greeting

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

    return server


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
