"""Shared wiring helpers for CLI, HTTP and MCP entrypoints.

Centralises runtime config loading and system-path isolation so unit tests running with
`APP_ENV=test` never write to `~/Desktop` or `~/.config/`.
"""

from __future__ import annotations

import logging
from pathlib import Path

from esp32_ai_studio.config.settings import AppConfig, load_config

logger = logging.getLogger(__name__)


def resolve_runtime_config(config: AppConfig | None = None) -> AppConfig:
    """Return an explicitly passed `AppConfig` or load settings from `.env`.

    Args:
        config: Optional pre-built configuration instance.

    Returns:
        Active `AppConfig`.
    """
    return config if config is not None else load_config()


def safe_user_path(config: AppConfig, target: Path, test_subdir: str) -> Path:
    """Guard user-directory writes against polluting host paths during automated tests.

    When `config.app_env == "test"` and `target` points outside `config.data_dir`, redirects
    the destination into `<data_dir>/_test_isolated/<test_subdir>/<filename>`.

    Args:
        config: Application configuration (checks `app_env` and `data_dir`).
        target: Requested output path (e.g. `~/Desktop/report.pdf`).
        test_subdir: Subfolder label under `_test_isolated/` used when isolating test runs.

    Returns:
        Resolved safe target path.
    """
    resolved_target = target.expanduser().resolve()
    resolved_data = config.data_dir.expanduser().resolve()
    if config.app_env == "test" and not resolved_target.is_relative_to(resolved_data):
        isolated = resolved_data / "_test_isolated" / test_subdir / resolved_target.name
        logger.debug("isolated test path %s -> %s", resolved_target, isolated)
        return isolated
    return target
