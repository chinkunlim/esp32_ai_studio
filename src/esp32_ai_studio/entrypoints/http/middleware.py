"""HTTP middleware: local-only guard, CORS for AI tools, request logging and download path guard.

- Local only (DNS-rebinding and CSRF guard): Host must be 127.0.0.1 / localhost (plus
  `HTTP_ALLOWED_HOSTS`, e.g. host.docker.internal or Tailscale hostnames), and state-changing
  browser requests must originate from this app or `HTTP_ALLOWED_ORIGINS`.
- Request id: every log line of one request carries its id (`X-Request-ID`) and access summary.
- Safe paths: `safe_resolve_under()` guarantees file downloads stay inside the intended root.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from esp32_ai_studio.config.logging_setup import new_run_id, reset_run_id, set_run_id
from esp32_ai_studio.config.settings import AppConfig

logger = logging.getLogger(__name__)
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def local_hosts(config: AppConfig) -> list[str]:
    """Host names this app answers to.

    Args:
        config: Application settings.

    Returns:
        127.0.0.1, localhost and `HTTP_ALLOWED_HOSTS`.
    """
    return ["127.0.0.1", "localhost", *config.http_allowed_hosts]


def safe_resolve_under(root: Path, relative_path: str) -> Path:
    """Resolve a download or static relative path safely inside `root`.

    Args:
        root: Allowed root directory.
        relative_path: User- or URL-supplied relative path.

    Returns:
        Resolved absolute path strictly inside `root`.

    Raises:
        ValueError: When the resolved path escapes `root` via `..` or symlinks.
    """
    base = root.resolve()
    candidate = (base / relative_path).resolve()
    if not candidate.is_relative_to(base):
        raise ValueError("path escapes allowed root directory")
    return candidate


def add_local_only_guard(app: FastAPI, config: AppConfig) -> None:
    """Refuse foreign Host headers and state changes from foreign web pages; allow CORS for AI tools.

    Args:
        app: Application to protect.
        config: Application settings (port, extra hosts and origins).
    """
    names = {h.lower() for h in local_hosts(config)}
    hosts = {*names, *(f"{h}:{config.http_port}" for h in names)}
    origins = {f"http://{h}:{config.http_port}" for h in ("127.0.0.1", "localhost")}
    origins |= set(config.http_allowed_origins)

    @app.middleware("http")
    async def local_only(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Check Host and Origin before handling the request.

        Args:
            request: Incoming request.
            call_next: The rest of the application.

        Returns:
            The response, or 403 for a request that is not local.
        """
        host = (request.headers.get("host") or "").lower()
        origin = request.headers.get("origin")
        host_ok = bool(host) and (host in hosts or host.split(":", 1)[0] in names)
        if not host_ok or (request.method not in SAFE_METHODS and origin and origin not in origins):
            logger.warning("refused host=%s origin=%s %s %s", host, origin, request.method, request.url.path)
            return JSONResponse({"detail": "only local requests are allowed"}, status_code=403)
        return await call_next(request)

    if config.http_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(config.http_allowed_origins),
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-ID", "Mcp-Session-Id"],
        )


def add_request_logging(app: FastAPI) -> None:
    """Install the request-logging middleware.

    Args:
        app: Application to wrap.
    """

    @app.middleware("http")
    async def log_request(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Tag the request with an id, log its result and duration, and log failures with traceback.

        Args:
            request: Incoming request.
            call_next: The rest of the application.

        Returns:
            The response, with an `X-Request-ID` header.
        """
        request_id = request.headers.get("X-Request-ID") or new_run_id()
        token = set_run_id(request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            ms = (time.perf_counter() - start) * 1000
            logger.exception("%s %s failed after %.1f ms", request.method, request.url.path, ms)
            raise
        finally:
            reset_run_id(token)
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        ms = (time.perf_counter() - start) * 1000
        path, status = request.url.path, response.status_code
        logger.log(level, "[%s] %s %s -> %s (%.1f ms)", request_id, request.method, path, status, ms)
        response.headers["X-Request-ID"] = request_id
        return response
