"""Start-up port preflight check: identify busy ports instead of failing with an opaque bind error."""

from __future__ import annotations

import logging
import socket
import subprocess

logger = logging.getLogger(__name__)


def port_is_free(host: str, port: int) -> bool:
    """Return whether a TCP port can be bound on the given host.

    Uses `SO_REUSEADDR` so sockets in `TIME_WAIT` from a recently stopped server do not
    trigger false positives while live listeners still fail to bind.

    Args:
        host: Address to bind, e.g. `127.0.0.1`.
        port: TCP port number.

    Returns:
        True when no process is actively listening on `(host, port)`.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def _port_owner(port: int) -> str:
    """Describe the process listening on a port using `lsof` when available.

    Args:
        port: TCP port number.

    Returns:
        Comma-separated `command (PID n)` strings, or an empty string when unknown.
    """
    try:
        out = subprocess.run(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as err:
        logger.warning("could not run lsof for port %d: %s", port, err)
        return ""
    rows = [line.split() for line in out.splitlines()[1:] if line.strip()]
    return ", ".join(sorted({f"{r[0]} (PID {r[1]})" for r in rows if len(r) > 1}))


def busy_port_message(host: str, port: int, app_name: str) -> str:
    """Explain clearly which process holds the requested port and how to resolve it.

    Args:
        host: Host address the server attempted to bind.
        port: TCP port number.
        app_name: Human-readable service name.

    Returns:
        Diagnostic message pointing to the machine-wide `PORTS.md` registry.
    """
    owner = _port_owner(port) or "未知的程式"
    return (
        f"埠號 {port} 已被 {owner} 佔用，{app_name} 沒有啟動。\n"
        f"如果該服務已經在執行，請直接開啟 http://{host}:{port}；\n"
        "否則請先關閉佔用程式，或在 .env 改用其他 HTTP_PORT"
        "（開新埠號前請先查 ~/Desktop/projects/00 init_dev_env/PORTS.md）。"
    )
