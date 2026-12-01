"""Configuration layer: the ONLY layer allowed to read environment variables.

Loads settings once at startup into an immutable `AppConfig` so every other layer
receives plain values instead of touching `os.environ`.

Data lives OUTSIDE the project folder: `DATA_DIR` (default `../../projects-data/esp32-ai-studio`) holds
input/, output/, needs_review/, state/, db/ and logs/. The project folder only holds code,
docs and small test fixtures. A relative `DATA_DIR` is resolved from the project folder (never
from the current working directory), so the project and its data can be moved together.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = "../../projects-data/esp32-ai-studio"


def resolve_data_dir(raw: str) -> Path:
    """Turn a `DATA_DIR` value into an absolute path.

    Args:
        raw: Value from `.env`; relative paths are relative to the project folder, `~` is expanded.

    Returns:
        The absolute data folder.
    """
    path = Path(raw.strip()).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


# Keys whose project `.env` value beats an inherited environment variable. `DATA_DIR` is a common
# name (e.g. Open WebUI's `export DATA_DIR=...` in ~/.zshrc) and must never point a project elsewhere.
PROJECT_FILE_WINS = ("DATA_DIR",)


def load_dotenv_file(path: Path) -> None:
    """Load `KEY=value` lines from a `.env` file.

    Variables that are already set win (so `LOG_LEVEL=DEBUG uv run ...` works), except the keys in
    `PROJECT_FILE_WINS`, where the project's own `.env` always wins.

    Args:
        path: The `.env` file (missing files are ignored).
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("\"'")
            if key in PROJECT_FILE_WINS and value:
                os.environ[key] = value
            else:
                os.environ.setdefault(key, value)


@dataclass(frozen=True)
class AppConfig:
    """Immutable application settings.

    Attributes:
        app_env: Deployment environment name, e.g. `development` or `production`.
        log_level: Logging level name, e.g. `INFO` or `DEBUG`.
        log_to_file: Also write `<data_dir>/logs/app.log` and `errors.log` (default on; tests turn it off).
        timeout_seconds: Timeout for outgoing API calls.
        ollama_base_url: Local Ollama endpoint (always 127.0.0.1, never localhost / 0.0.0.0).
        data_dir: Root folder for all data, outside the project folder.
        http_host: Address the HTTP server binds to (127.0.0.1 only; never 0.0.0.0).
        http_port: HTTP server port.
        http_allowed_hosts: Extra accepted Host names, e.g. host.docker.internal (Docker).
        http_allowed_origins: Web pages that may call the API (Open WebUI: http://127.0.0.1:8080).
    """

    app_env: str = "development"
    log_level: str = "INFO"
    log_to_file: bool = True
    timeout_seconds: int = 15
    ollama_base_url: str = "http://127.0.0.1:11434"
    data_dir: Path = resolve_data_dir(DEFAULT_DATA_DIR)
    http_host: str = "127.0.0.1"
    http_port: int = 8000
    http_allowed_hosts: tuple[str, ...] = ()
    http_allowed_origins: tuple[str, ...] = ("http://127.0.0.1:8080",)
    openai_api_key: str = ""
    env_file_path: Path = PROJECT_ROOT / ".env"

    @property
    def input_dir(self) -> Path:
        """Folder with files waiting to be processed.

        Returns:
            `<data_dir>/input`.
        """
        return self.data_dir / "input"

    @property
    def output_dir(self) -> Path:
        """Folder for produced results.

        Returns:
            `<data_dir>/output`.
        """
        return self.data_dir / "output"

    @property
    def needs_review_dir(self) -> Path:
        """Quarantine for failed or low-confidence items (batches never stop for them).

        Returns:
            `<data_dir>/needs_review`.
        """
        return self.data_dir / "needs_review"

    @property
    def state_dir(self) -> Path:
        """Folder for progress / resume state.

        Returns:
            `<data_dir>/state`.
        """
        return self.data_dir / "state"

    @property
    def logs_dir(self) -> Path:
        """Folder for log files.

        Returns:
            `<data_dir>/logs`.
        """
        return self.data_dir / "logs"


def _csv(value: str) -> tuple[str, ...]:
    """Split a comma-separated setting.

    Args:
        value: Raw text such as `a, b`.

    Returns:
        The non-empty, stripped items.
    """
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _flag(value: str) -> bool:
    """Interpret an environment flag.

    Args:
        value: Raw text such as `1`, `true`, `yes`.

    Returns:
        True for 1 / true / yes / on (case-insensitive).
    """
    return value.strip().lower() in ("1", "true", "yes", "on")


def load_config() -> AppConfig:
    """Read and validate configuration from `.env` and environment variables.

    Returns:
        A populated `AppConfig`.

    Raises:
        ValueError: When a numeric setting is not an integer.
    """
    load_dotenv_file(PROJECT_ROOT / ".env")
    data_dir = resolve_data_dir(os.environ.get("DATA_DIR", DEFAULT_DATA_DIR))
    logger.debug("config loaded data_dir=%s", data_dir)
    return AppConfig(
        app_env=os.environ.get("APP_ENV", "development").strip(),
        log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper(),
        log_to_file=_flag(os.environ.get("LOG_TO_FILE", "true")),
        timeout_seconds=int(os.environ.get("API_TIMEOUT_SECONDS", "15")),
        ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/"),
        data_dir=data_dir,
        http_host=os.environ.get("HTTP_HOST", "127.0.0.1").strip(),
        http_port=int(os.environ.get("HTTP_PORT", "8000")),
        http_allowed_hosts=_csv(os.environ.get("HTTP_ALLOWED_HOSTS", "")),
        http_allowed_origins=_csv(os.environ.get("HTTP_ALLOWED_ORIGINS", "http://127.0.0.1:8080")),
        openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
        env_file_path=PROJECT_ROOT / ".env",
    )


def mask_api_key(api_key: str) -> str:
    """Return a masked preview of an API key so the full secret is never sent to the UI.

    Args:
        api_key: Raw API key string.

    Returns:
        Masked string like `sk-••••1234`, or empty string if unset.
    """
    cleaned = api_key.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "••••"
    return f"{cleaned[:3]}••••{cleaned[-4:]}"


def read_openai_api_key(env_path: Path, fallback: str = "") -> str:
    """Read the current `OPENAI_API_KEY` from `.env`, falling back to `fallback`.

    Args:
        env_path: Path to the `.env` file.
        fallback: Initial config value if `.env` has no `OPENAI_API_KEY` line.

    Returns:
        Trimmed API key string, or empty string if not configured.
    """
    if not env_path.is_file():
        return fallback.strip()
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key.strip() == "OPENAI_API_KEY":
            return value.strip().strip("\"'")
    return fallback.strip()


def _upsert_env_line(lines: list[str], key_name: str, value: str) -> list[str]:
    """Replace or append a `KEY=value` line in `.env` lines.

    Args:
        lines: Existing `.env` file lines.
        key_name: Environment variable name.
        value: New value to set.

    Returns:
        Updated list of lines.
    """
    updated = False
    new_lines: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, _, _ = stripped.partition("=")
            if key.strip() == key_name:
                new_lines.append(f"{key_name}={value}")
                updated = True
                continue
        new_lines.append(raw)
    if not updated:
        new_lines.append(f"{key_name}={value}")
    return new_lines


def save_openai_api_key(env_path: Path, api_key: str) -> str:
    """Persist `OPENAI_API_KEY` to `.env` with `0o600` permissions and update `os.environ`.

    Args:
        env_path: Path to the `.env` file.
        api_key: New OpenAI API key (pass empty string to clear it).

    Returns:
        Masked preview of the saved key.
    """
    cleaned = api_key.strip().replace("\n", "").replace("\r", "")
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.is_file() else []
    new_lines = _upsert_env_line(lines, "OPENAI_API_KEY", cleaned)

    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    try:
        os.chmod(env_path, 0o600)
    except OSError:
        pass

    if cleaned:
        os.environ["OPENAI_API_KEY"] = cleaned
    else:
        os.environ.pop("OPENAI_API_KEY", None)

    logger.info("updated OPENAI_API_KEY in %s (configured=%s)", env_path.name, bool(cleaned))
    return mask_api_key(cleaned)
