"""HTTP server entrypoint: `uv run esp32-ai-studio-server` (listens on 127.0.0.1 only by default)."""

from __future__ import annotations

import logging
import sys

import uvicorn

from esp32_ai_studio.config.logging_setup import setup_logging
from esp32_ai_studio.config.settings import load_config
from esp32_ai_studio.entrypoints.http.app import create_app
from esp32_ai_studio.entrypoints.http.port_check import busy_port_message, port_is_free

logger = logging.getLogger(__name__)


def main() -> None:
    """Start uvicorn on `HTTP_HOST` / `HTTP_PORT` from `.env` (default 127.0.0.1)."""
    config = load_config()
    setup_logging(config.log_level, config.logs_dir if config.log_to_file else None)
    if not port_is_free(config.http_host, config.http_port):
        msg = busy_port_message(config.http_host, config.http_port, "esp32_ai_studio")
        logger.error(msg)
        print(msg, file=sys.stderr)
        raise SystemExit(1)
    logger.info("server starting http://%s:%s", config.http_host, config.http_port)
    # log_config=None: uvicorn's own messages go through our handlers and format (run id, files)
    uvicorn.run(create_app(config), host=config.http_host, port=config.http_port, log_config=None)


if __name__ == "__main__":
    main()
