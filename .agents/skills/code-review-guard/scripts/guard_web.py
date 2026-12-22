"""Web / MCP / migration checks for code-review-guard (SPEC-011 R17).

Purpose:
    Three framework rules an agent forgot easily and a tool can see:
      - RULE-WEB-002: no `app = FastAPI(...)` at module level; build it inside `create_app(...)`.
      - RULE-WEB-023: an MCP tool whose name says it writes (create/delete/update/set/remove/write/
        apply/push) must take a `confirm` parameter.
      - RULE-WEB-034: a migration file that is already committed is never edited; add a revision.
    Each check returns `(severity, line, message)`; review_guard adds the file and the rule info.
"""

from __future__ import annotations

import ast
import logging
import re
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)
WRITE_VERBS = ("create", "delete", "update", "set", "remove", "write", "apply", "push")
MIGRATION_DIRS = ("alembic/versions/", "migrations/versions/")


def module_app_issues(tree: ast.Module) -> list[tuple[str, int, str]]:
    """Find `FastAPI(...)` created at module level instead of inside a factory.

    Args:
        tree: Parsed module.

    Returns:
        Findings.
    """
    found = []
    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        if isinstance(value, ast.Call) and getattr(value.func, "id", getattr(value.func, "attr", "")) == "FastAPI":
            found.append(("IMPORTANT", node.lineno, "[WebApp] 模組頂層建立了 FastAPI()；改在 `create_app(config, ...)` 裡建立（測試才能注入設定）。"))
    return found


def _is_tool(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Whether a function is registered as an MCP tool by a decorator (`@server.tool()`, `@mcp.tool`).

    Args:
        node: Function definition.

    Returns:
        True for tool functions.
    """
    for dec in node.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if getattr(target, "attr", getattr(target, "id", "")) == "tool":
            return True
    return False


def mcp_confirm_issues(tree: ast.Module, rel: str) -> list[tuple[str, int, str]]:
    """Find write-style MCP tools without a `confirm` parameter.

    Args:
        tree: Parsed module.
        rel: Repo-relative path (only MCP entrypoints are checked).

    Returns:
        Findings.
    """
    if "mcp" not in Path(rel).name:
        return []
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_tool(node):
            verb = node.name.split("_", 1)[0]
            params = {a.arg for a in node.args.args + node.args.kwonlyargs}
            if verb in WRITE_VERBS and "confirm" not in params:
                found.append(("IMPORTANT", node.lineno, f"[McpConfirm] MCP 工具 `{node.name}` 會改資料，要有 `confirm: bool = False`，沒有確認就只回預覽。"))
    return found


def edited_migration_issues(root: Path) -> list[tuple[str, int, str]]:
    """Find committed migration files that are modified in the working tree.

    Args:
        root: Project root.

    Returns:
        Findings with the file path in the message (line 1).
    """
    res = subprocess.run(["git", "diff", "--name-only", "--diff-filter=M", "HEAD"], cwd=root, capture_output=True, text=True, check=False)
    files = [f for f in res.stdout.splitlines() if f.startswith(MIGRATION_DIRS) and f.endswith(".py")] if res.returncode == 0 else []
    return [("IMPORTANT", 1, f"[Migration] 修改了已 commit 的遷移檔 `{f}`；不要改舊的遷移，新增一個 revision。") for f in files]


def is_write_verb(name: str) -> bool:
    """Whether a tool name starts with a write verb (exposed for tests and docs).

    Args:
        name: Tool function name.

    Returns:
        True for write-style names.
    """
    return bool(re.match(rf"^({'|'.join(WRITE_VERBS)})(_|$)", name))
