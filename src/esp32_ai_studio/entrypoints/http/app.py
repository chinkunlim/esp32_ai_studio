"""FastAPI application factory: routes.

Also mounts MCP at `/mcp` and installs the local-only guard.
`create_app()` receives its dependencies as arguments, so tests can pass a test config.
The same features are exposed three ways from one services layer: this JSON API (OpenAPI at
`/openapi.json`, usable as an Open WebUI tool server), MCP for AI agents (`/mcp`, and stdio via
`entrypoints/mcp_server.py`), and the web page when `web/` exists.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from esp32_ai_studio.config.settings import AppConfig
from esp32_ai_studio.domain.models import GreetingRequest
from esp32_ai_studio.entrypoints.http.middleware import add_local_only_guard, add_request_logging
from esp32_ai_studio.entrypoints.http.schemas import GreetingIn, GreetingOut
from esp32_ai_studio.entrypoints.mcp_server import build_mcp_server, mcp_http_routes, mcp_lifespan
from esp32_ai_studio.services.greeting import create_greeting

logger = logging.getLogger(__name__)


def operation_id(route: APIRoute) -> str:
    """Use the route function's name as its OpenAPI operationId (clean tool names for AI tools).

    Args:
        route: A FastAPI route.

    Returns:
        The name, e.g. `greet`.
    """
    return route.name


def create_app(config: AppConfig) -> FastAPI:
    """Build the FastAPI application.

    Args:
        config: Application settings.

    Returns:
        The configured application.
    """
    mcp = build_mcp_server(config)
    app = FastAPI(
        title="esp32_ai_studio",
        version="0.1.0",
        lifespan=mcp_lifespan(mcp),
        generate_unique_id_function=operation_id,
        description="Local API of esp32_ai_studio. AI agents can use the same features over MCP at /mcp.",
    )
    add_request_logging(app)
    add_local_only_guard(app, config)
    app.include_router(build_greeting_router(config))
    app.router.routes.extend(mcp_http_routes(mcp, config))  # before the static catch-all below
    logger.info("app created env=%s", config.app_env)
    return app


def build_greeting_router(config: AppConfig) -> APIRouter:
    """Create the health and greeting routes.

    Args:
        config: Application settings.

    Returns:
        Router with `/health` and `POST /greetings`.
    """
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        """Liveness check.

        Returns:
            Status and environment name.
        """
        return {"status": "ok", "environment": config.app_env}

    @router.post("/greetings", response_model=GreetingOut)
    def greet(body: GreetingIn) -> GreetingOut:
        """Create a greeting.

        Args:
            body: Validated request body.

        Returns:
            The greeting.
        """
        result = create_greeting(GreetingRequest(user_name=body.user_name), config)
        return GreetingOut(message=result.message, environment=result.environment)

    return router
