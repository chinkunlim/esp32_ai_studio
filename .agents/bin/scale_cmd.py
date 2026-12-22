#!/usr/bin/env python3
"""`agentctl scale show|set` — view and change the project scale (SPEC-003 R0.2, R0.5, R0.6; ADR-006).

Purpose:
    `show` prints the scale, the files it requires, the protections that stay on because of
    facts, and the change history. `set <feature|module|system>` always prints a dry-run first;
    `--yes` applies it:
      - raising: adds the missing template files (never overwrites), opens one ROADMAP `R-NN`
        (category 核心) per gap, removes out-of-date notes, records a new baseline;
      - lowering (needs `--reason`): deletes nothing, marks documents no tool maintains any more,
        lists in-progress task cards (they keep the scale they were created at), and records the
        reason in `.agents/scale-history.json`, a CHANGELOG fragment (`changelog.d/`) and the handoff board.
    `system → feature` is applied as `system → module` then `module → feature`. Setting the
    current scale again fills in its missing template files the same way as a raise.

Usage:
    python3 scripts/agentctl.py scale show
    python3 scripts/agentctl.py scale check                      # gate used by `agentctl check`
    python3 scripts/agentctl.py scale set system                 # dry-run
    python3 scripts/agentctl.py scale set system --yes
    python3 scripts/agentctl.py scale set module --reason "改為個人使用" --yes
"""
from __future__ import annotations

import argparse
from datetime import date
import json
import logging
import os
from pathlib import Path
import sys

FW = Path(__file__).resolve().parents[1]  # the framework's .agents folder: the project's own, or a shared copy (SPEC-009)
ROOT = FW.parent if (FW / "project.toml").is_file() else Path(os.environ.get("AGENTCTL_PROJECT_ROOT") or FW.parent).resolve()  # SPEC-009 R1.1
sys.path.insert(0, str(FW / "lib"))

import roadmap  # noqa: E402
import scale as sc  # noqa: E402
from changelog_fragments import write_fragment  # noqa: E402
from project_config import load_config, resolve_agent_identity  # noqa: E402

logger = logging.getLogger(__name__)
ACTIVE = ("open", "in_progress", "handed_off", "waiting_user")


def active_tasks(root: Path) -> list[dict]:
    """Task cards that are not finished or parked by the user.

    Args:
        root: Project root.

    Returns:
        Task dicts.
    """
    folder = root / ".agents" / "tasks"
    cards = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("TASK-*.json"))] if folder.is_dir() else []
    return [c for c in cards if c.get("status", "open") in ACTIVE]


def upgrade_plan(root: Path, config: dict, target: str) -> dict:
    """What raising the scale to `target` would do.

    Args:
        root: Project root.
        config: Loaded project configuration.
        target: New, higher scale.

    Returns:
        `{add: [paths], roadmap: [(category, title)], unmark: [paths]}`.
    """
    add = sorted(p for p in sc.required_files(root, config, target) if not (root / p).exists())
    titles = [("核心", f"檢查並填寫 {p}（{sc.SCALE_FILES[p][2]}）") for p in add if p != sc.ROADMAP]
    unmark = sorted({d for lvl, docs in sc.STALE_WHEN_BELOW.items() if sc.rank(lvl) <= sc.rank(target) for d in docs})
    marked = [d for d in unmark if (root / d).is_file() and sc.STALE_PREFIX in (root / d).read_text(encoding="utf-8")]
    return {"add": add, "roadmap": titles, "unmark": marked}


def downgrade_steps(current: str, target: str) -> list[tuple[str, str]]:
    """Split a downgrade into one-level steps (R0.6 step 5).

    Args:
        current: Current scale.
        target: Lower scale.

    Returns:
        `(from, to)` pairs, e.g. system→module, module→feature.
    """
    levels = sc.SCALES[sc.rank(target):sc.rank(current) + 1]
    return [(levels[i + 1], levels[i]) for i in reversed(range(len(levels) - 1))]


def print_downgrade(root: Path, config: dict, current: str, target: str) -> list[str]:
    """Print the dry-run of a downgrade.

    Args:
        root: Project root.
        config: Loaded project configuration.
        current: Current scale.
        target: Lower scale.

    Returns:
        Documents that will get the out-of-date note.
    """
    stale: list[str] = []
    kept_by_fact = sc.required_files(root, config, "feature")
    for high, low in downgrade_steps(current, target):
        print(f"\n▶ {high} → {low}")
        relaxed = [p for p, (lvl, _t, _d) in sc.SCALE_FILES.items() if lvl == high and p not in kept_by_fact]
        print("  從「錯誤」改為「建議」：" + (", ".join(relaxed) if relaxed else "（無）"))
        docs = [d for d in sc.STALE_WHEN_BELOW.get(high, []) if (root / d).is_file()]
        print("  不再由工具維護（加上過時提醒）：" + (", ".join(docs) if docs else "（無）"))
        stale += docs
    print("\n🛡️ 依事實繼續生效的保護：")
    for name, why in sc.active_facts(root, config):
        print(f"  - {name}（{why}）")
    print("📁 不刪除任何檔案；CI workflow 照常執行。")
    tasks = active_tasks(root)
    if tasks:
        print("📋 進行中的任務卡（維持建立時的級別驗收）：")
        for t in tasks:
            print(f"  - {t.get('id')} {t.get('title')}（建立時 {t.get('scale_at_create', current)} 級）")
    return stale


def apply_change(root: Path, config: dict, current: str, target: str, reason: str, agent: str) -> None:
    """Apply a confirmed scale change.

    Args:
        root: Project root.
        config: Loaded project configuration.
        current: Current scale.
        target: New scale.
        reason: Why (required for a downgrade).
        agent: Agent name for the history.
    """
    toml = root / ".agents" / "project.toml"
    toml.write_text(sc.set_project_scale(toml.read_text(encoding="utf-8"), target), encoding="utf-8")
    config.setdefault("project", {})["scale"] = target
    name = config.get("project", {}).get("name") or root.name
    if sc.rank(target) >= sc.rank(current):
        plan = upgrade_plan(root, config, target)
        written = sc.add_missing_files(root, plan["add"], name)
        if target == "system" and sc.add_mapping_sections(root):
            written.append("docs/architecture/ARCHITECTURE.md（OWASP／Twelve-Factor 對照）")
        ids = roadmap.append(root / sc.ROADMAP, plan["roadmap"], f"scale set {target} {date.today()}") if (root / sc.ROADMAP).is_file() else []
        for doc in plan["unmark"]:
            sc.clear_stale(root, doc)
        print(f"✅ 已補上：{', '.join(written) or '（無）'}；ROADMAP 新增：{', '.join(ids) or '（無）'}")
        sc.record_baseline(root, config, target, "upgrade")
    else:
        for high, _low in downgrade_steps(current, target):
            for doc in sc.STALE_WHEN_BELOW.get(high, []):
                sc.mark_stale(root, doc, high)
        sc.record_baseline(root, config, target, "downgrade")
    sc.append_history(root, {"date": date.today().isoformat(), "from": current, "to": target, "reason": reason, "agent": agent,
                             "tasks": [t.get("id") for t in active_tasks(root)]})
    changelog = root / "CHANGELOG.md"
    if changelog.is_file():
        line = f"補齊 {target} 級範本檔" if target == current else f"專案規模 {current} → {target}" + (f"：{reason}" if reason else "")
        write_fragment(root, "Changed", line)  # SPEC-008 R2: never the shared CHANGELOG.md
    note_handoff(root, current, target, reason, agent)


def note_handoff(root: Path, current: str, target: str, reason: str, agent: str) -> None:
    """Add the change to the handoff board (best effort).

    Args:
        root: Project root.
        current: Old scale.
        target: New scale.
        reason: Why.
        agent: Agent name.
    """
    try:
        import agent_task  # same folder; ROOT-bound helpers
        agent_task.update_handoff_file(f"專案規模 {current} → {target}", agent, [f"**原因**: {reason or '升級'}"], root=root)
    except (ImportError, OSError) as exc:
        logger.warning("handoff note skipped: %s", exc)


def cmd_show(root: Path, config: dict) -> int:
    """Print the current scale, required files, facts and history.

    Args:
        root: Project root.
        config: Loaded project configuration.

    Returns:
        0.
    """
    current = sc.project_scale(config)
    print(f"📐 專案規模：{current}（可用：{'|'.join(sc.SCALES)}）")
    for path, why in sorted(sc.required_files(root, config, current).items()):
        print(f"  {'✅' if (root / path).exists() else '❌'} {path}（{why}）")
    higher = [p for p, (lvl, _t, _d) in sc.SCALE_FILES.items() if sc.rank(lvl) > sc.rank(current) and not (root / p).exists()]
    if higher:
        print("  💡 更高級別才需要：" + ", ".join(higher))
    print("🛡️ 依事實生效的保護：" + "；".join(n for n, _w in sc.active_facts(root, config)))
    for h in sc.load_history(root)[-3:]:
        print(f"  🕘 {h['date']} {h['from']} → {h['to']}：{h.get('reason') or '-'}（{h.get('agent', '-')}）")
    return 0


def cmd_set(root: Path, config: dict, args: argparse.Namespace) -> int:
    """Dry-run or apply a scale change.

    Args:
        root: Project root.
        config: Loaded project configuration.
        args: Parsed `set` arguments.

    Returns:
        0 on success (or dry-run), 2 on invalid input.
    """
    current, target = sc.project_scale(config), sc.validate(args.level)
    if target == current and not upgrade_plan(root, config, target)["add"]:
        print(f"ℹ️ 專案規模已經是 {current}，必要檔案也都齊全。")
        return 0
    lowering = sc.rank(target) < sc.rank(current)
    if lowering and not args.reason.strip():
        print(f'❌ 降級必須寫原因：agentctl scale set {target} --reason "<原因>"（R0.6）', file=sys.stderr)
        return 2
    verb = "⬇️ 降級" if lowering else ("⬆️ 升級" if target != current else "🧩 補齊")
    print(f"{verb}：{current} → {target}{'' if args.yes else '（dry-run）'}")
    if lowering:
        print_downgrade(root, config, current, target)
    else:
        plan = upgrade_plan(root, config, target)
        print("  補上範本（不覆蓋既有檔案）：" + (", ".join(plan["add"]) or "（無）"))
        if target == "system":
            print("  ARCHITECTURE.md 缺少時加上 OWASP Top 10 與 Twelve-Factor 對照兩節（只加不改）")
        print("  ROADMAP 新增（核心）：" + ("；".join(t for _c, t in plan["roadmap"]) or "（無）"))
        print("  既有文件的缺漏只列為「建議補」；升級後新增或修改的文件才是「必須修」。")
        if plan["unmark"]:
            print("  重新由工具維護（移除過時提醒，降級期間的建議請再檢查）：" + ", ".join(plan["unmark"]))
    if not args.yes:
        print(f"\n確認後執行：agentctl scale set {target}" + (f' --reason "{args.reason}"' if args.reason else "") + " --yes")
        return 0
    agent = args.agent or resolve_agent_identity("", root=root)[0]
    apply_change(root, config, current, target, args.reason.strip(), agent)
    print(f"✅ 專案規模已改為 {target}。")
    return 0


def cmd_check(root: Path, config: dict) -> int:
    """`check` gate: required files for the scale and the work scope of active task cards.

    Args:
        root: Project root.
        config: Loaded project configuration.

    Returns:
        1 when something must be fixed, else 0.
    """
    import work_scope

    errors, notes = sc.file_findings(root, config)
    task_errors, task_notes = work_scope.task_findings(root, config)
    for line in [*errors, *task_errors, *notes, *task_notes]:
        print(line)
    if not errors and not task_errors:
        print(f"✅ 專案規模 {sc.project_scale(config)}：必要檔案齊全，任務卡的工作規模相符")
    return 1 if errors or task_errors else 0


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point.

    Args:
        argv: Arguments; defaults to `sys.argv[1:]`.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description="查看與調整專案規模（feature / module / system）")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("show", help="查看目前規模、必要檔案與依事實生效的保護")
    sub.add_parser("check", help="檢查必要檔案與任務卡的工作規模（agentctl check 的一關）")
    p_set = sub.add_parser("set", help="調整規模（預設 dry-run，--yes 才執行）")
    p_set.add_argument("level", help="feature | module | system")
    p_set.add_argument("--reason", default="", help="原因（降級必填）")
    p_set.add_argument("--yes", action="store_true", help="確認執行")
    p_set.add_argument("--agent", default="", help="操作的 Agent 名稱")
    args = parser.parse_args(argv)
    config = load_config(ROOT)
    try:
        if args.cmd == "set":
            return cmd_set(ROOT, config, args)
        return cmd_check(ROOT, config) if args.cmd == "check" else cmd_show(ROOT, config)
    except sc.ScaleError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
