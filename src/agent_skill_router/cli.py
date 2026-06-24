from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .activator import create_activation_plan, render_activation_markdown, render_online_activation_markdown
from .bootstrap import bootstrap_skill
from .detector import detect_project
from .discovery import discover_capabilities
from .doctor import run_doctor
from .guidance import setup_codex_guidance
from .installer import install_skill
from .recommender import recommend_capabilities
from .risk import assess_risk
from .scanner import scan_capabilities
from .selector import select_capabilities


def _print_json(data: dict[str, Any] | list[dict[str, Any]]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def _yes_no_unknown(value: bool | None) -> str:
    return "unknown" if value is None else _yes_no(value)


def _render_doctor(data: dict[str, Any]) -> str:
    core = data["core_status"]
    cli = data["cli_status"]
    git = data["git_status"]
    lines = [
        "Agent Skill Router Doctor",
        "",
        "Core status:",
        f"- Python module: {'available' if core['python_module_available'] else 'missing'}",
        f"- User skill installed: {_yes_no(core['installed_as_user_skill'])}",
        f"- Repo skill installed: {_yes_no(core['installed_as_repo_skill'])}",
        f"- Codex guidance installed: {_yes_no(core['codex_agents_md_exists'])}",
        f"- Codex can discover skill: {'likely yes' if core['codex_can_discover_skill'] else 'no'}",
        f"- User skill update available: {_yes_no_unknown(core.get('user_skill_update_available'))}",
        "",
        "CLI status:",
        f"- agent-skill-router command in PATH: {_yes_no(cli['command_available'])}",
        f"- Fallback command: {cli['fallback_command']}",
        f"- Python Scripts directory: {cli['scripts_dir'] or 'unknown'}",
        f"- Python Scripts directory in PATH: {_yes_no(cli['scripts_dir_in_path'])}",
    ]
    issues: list[str] = []
    if not cli["command_available"]:
        issues.extend(
            [
                "- Python Scripts directory is not in PATH.",
                f"  You can still use: {cli['fallback_command']} <command>",
            ]
        )
        if cli.get("path_fix_command"):
            issues.append(f"  Optional PowerShell PATH command: {cli['path_fix_command']}")
    if not git["git_available"]:
        issues.extend(
            [
                "- Git is not in PATH.",
                "  This does not affect local scan/select/activate.",
                "  It does not affect Codex discovering an installed user skill.",
                "  It only affects GitHub publishing, git clone, or git-based install flows.",
            ]
        )
    if core["installed_as_user_skill"]:
        issues.append("- Core skill is installed and usable; PATH/Git issues are not blockers.")
    if issues:
        lines.extend(["", "Non-blocking issues:", *issues])
    lines.extend(["", "Recommended next steps:"])
    for index, step in enumerate(data.get("recommended_next_steps") or [data["recommended_next_step"]], 1):
        lines.append(f"{index}. {step}")
    return "\n".join(lines)


def _render_scan(data: dict[str, Any]) -> str:
    lines = [f"Agent Skill Router scan: {data['root']}"]
    for key, title in (
        ("skills", "Skills"),
        ("instruction_files", "Instruction files"),
        ("mcp_configs", "MCP configs"),
        ("project_files", "Project markers"),
    ):
        lines.append(f"\n{title}:")
        items = data[key]
        if not items:
            lines.append("- none found")
        for item in items:
            name = item.get("name") or item.get("kind")
            lines.append(f"- {name} ({item.get('kind')}) {item['path']}")
    return "\n".join(lines)


def _selection_data(root: Path, task: str | None = None) -> dict[str, Any]:
    scan = scan_capabilities(root)
    detection = detect_project(root, scan)
    return select_capabilities(detection, scan, task=task).to_dict()


def _render_select(data: dict[str, Any]) -> str:
    lines = [
        f"Found {data['local_capability_count']} local capabilities.",
        f"Selected {len(data['selected_skills'])} best matching skills.",
    ]
    if data["selected_skills"]:
        for index, skill in enumerate(data["selected_skills"], start=1):
            lines.append(f"{index}. {skill['name']}")
            lines.append(f"   score: {skill['score']:.2f}")
            lines.append(f"   path: {skill['path']}")
            lines.append(f"   why: {skill['why']}")
            lines.append(f"   risk_warning: {skill['risk_warning']}")
    else:
        lines.append("No local skill matched strongly enough.")
        lines.append("Fallback recommendations:")
        for rec in data["fallback_recommendations"]:
            lines.append(f"- {rec['name']} [{rec['category']}]: {rec['why']}")
    return "\n".join(lines)


def _activation_plan(root: Path, task: str | None = None):
    scan = scan_capabilities(root)
    detection = detect_project(root, scan)
    selection = select_capabilities(detection, scan, task=task)
    return create_activation_plan(selection, task=task)


def _render_discover(data: dict[str, Any]) -> str:
    profile = data["project_profile"]
    lines = [
        "## Project profile",
        "",
        f"- Project type: {profile['project_type']}",
        f"- Languages: {', '.join(profile['languages']) if profile['languages'] else 'unknown'}",
        f"- Test tools: {', '.join(profile['test_tools']) if profile['test_tools'] else 'none'}",
        f"- Task: {data.get('task', '')}",
        "",
        "## Local result",
        "",
    ]
    if data["local_selected_skills"]:
        lines.append("High-confidence local skill found. Prefer using it before online candidates.")
        for skill in data["local_selected_skills"]:
            lines.append(f"- {skill['name']} ({skill['score']:.2f}) at {skill['path']}")
    else:
        lines.append("No high-confidence local skill found.")
    lines.extend(["", "## Online candidates closest to this project", ""])
    if data["online_candidates"]:
        for index, candidate in enumerate(data["online_candidates"], start=1):
            lines.append(f"### {index}. {candidate['name']}")
            lines.append(f"- URL: {candidate['url']}")
            lines.append(f"- Final score: {candidate['final_score']:.2f}")
            lines.append("- Why closest:")
            for signal in candidate["matched_project_signals"]:
                lines.append(f"  - {signal}")
            lines.append(f"- Install target: `{candidate['install_target']}`")
            lines.append(f"- Install preview: {candidate['install_preview']}")
            lines.append(f"- Safety note: {candidate['safety_note']}")
            lines.append("")
    else:
        lines.append("No online candidates available.")
        if data["fallback_recommendations"]:
            lines.append("")
            lines.append("Fallback recommendations:")
            for rec in data["fallback_recommendations"]:
                lines.append(f"- {rec['name']} [{rec['category']}]: {rec['why']}")
    if data["network_status"].get("error"):
        lines.append("")
        lines.append(f"Network error: {data['network_status']['error']}")
    return "\n".join(lines)


def _report_data(root: Path, task: str | None = None) -> dict[str, Any]:
    scan = scan_capabilities(root)
    detection = detect_project(root, scan)
    recs = recommend_capabilities(detection, scan, task=task)
    return {
        "project_type": detection.to_dict(),
        "scan": scan.to_dict(),
        "recommendations": [rec.to_dict() for rec in recs],
        "risk_reminders": [
            "Default behavior is read-only.",
            "No third-party skill is installed automatically.",
            "No remote script is executed.",
            "No local scan results are uploaded.",
            "Risk checks are static scans and cannot prove absolute safety.",
        ],
        "next_steps": [
            "Review existing instruction files before adding new ones.",
            "Inspect any recommended skill scripts before installation.",
            "Run agent-skill-router risk <path> before trusting a skill directory.",
        ],
    }


def _markdown_report(root: Path, task: str | None = None) -> str:
    data = _report_data(root, task=task)
    scan = data["scan"]
    detection = data["project_type"]
    recs = data["recommendations"]
    lines = [
        "# Agent Skill Router Report",
        "",
        f"- Project root: `{scan['root']}`",
        f"- Project type: `{detection['primary_type']}`",
        "",
        "## Discovered Skills",
    ]
    lines.extend([f"- `{item['name']}` at `{item['path']}`" for item in scan["skills"]] or ["- None found."])
    lines.append("")
    lines.append("## Agent Instruction Files")
    lines.extend([f"- `{item['kind']}` at `{item['path']}`" for item in scan["instruction_files"]] or ["- None found."])
    lines.append("")
    lines.append("## MCP Configs")
    lines.extend([f"- `{item['kind']}` at `{item['path']}`" for item in scan["mcp_configs"]] or ["- None found."])
    lines.append("")
    lines.append("## Missing Capabilities And Recommendations")
    for rec in recs:
        status = "already installed" if rec["already_installed"] else "recommended"
        lines.append(f"- `{rec['name']}` ({rec['category']}, {status}, confidence {rec['confidence']:.2f})")
        lines.append(f"  - Best for: {rec['best_for']}")
        lines.append(f"  - Why: {rec['why']}")
        lines.append(f"  - Matched reason: {rec['matched_reason']}")
        lines.append(f"  - Missing capability: {rec['missing_capability']}")
        lines.append(f"  - Beginner friendly: {rec['beginner_friendly']}")
        lines.append(f"  - Install target: `{rec['install_target']}`")
        lines.append(f"  - Safety: {rec['safety_note']}")
    lines.append("")
    lines.append("## Risk Reminders")
    lines.extend([f"- {note}" for note in data["risk_reminders"]])
    lines.append("")
    lines.append("## Next Steps")
    lines.extend([f"- {step}" for step in data["next_steps"]])
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-skill-router")
    parser.add_argument("--root", default=".", help="Project root to inspect.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="Scan local skills, instructions, MCP configs, and project markers.")
    scan.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    detect = subparsers.add_parser("detect", help="Detect project type from local markers.")
    detect.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    recommend = subparsers.add_parser("recommend", help="Recommend missing skills or agents.")
    recommend.add_argument("--task", default=None, help="Optional user task to bias recommendations.")
    recommend.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    recommend.add_argument("--online", action="store_true", help="Search online providers when no local high-confidence skill exists.")
    recommend.add_argument("--no-cache", action="store_true", help="Bypass online discovery cache.")

    discover = subparsers.add_parser("discover", help="Project-aware local and optional online skill discovery.")
    discover.add_argument("--task", default=None, help="Optional user task to bias discovery.")
    discover.add_argument("--online", action="store_true", help="Enable GitHub/catalog online discovery.")
    discover.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    discover.add_argument("--output", default=None, help="Write discovery JSON to this path.")
    discover.add_argument("--no-cache", action="store_true", help="Bypass online discovery cache.")

    select = subparsers.add_parser("select", help="Select the best local skills for the current task.")
    select.add_argument("--task", default=None, help="Optional user task to bias selection.")
    select.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    activate = subparsers.add_parser("activate", help="Generate a Codex activation plan from selected local skills.")
    activate.add_argument("--task", default=None, help="Optional user task to bias selection.")
    activate.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    activate.add_argument("--output", default=None, help="Write activation plan to this path.")
    activate.add_argument("--online", action="store_true", help="Use online discovery when no local high-confidence skill exists.")
    activate.add_argument("--no-cache", action="store_true", help="Bypass online discovery cache.")

    report = subparsers.add_parser("report", help="Write a complete report.")
    report.add_argument("--task", default=None, help="Optional user task to bias recommendations.")
    report.add_argument("--output", default=None, help="Write report to this path.")
    report.add_argument("--json", action="store_true", help="Emit machine-readable report JSON.")

    risk = subparsers.add_parser("risk", help="Assess script risk for a skill or script path.")
    risk.add_argument("path", help="Skill directory or script path to inspect.")
    risk.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    doctor = subparsers.add_parser("doctor", help="Check whether this machine is ready to use agent-skill-router.")
    doctor.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    bootstrap = subparsers.add_parser("bootstrap", help="Install this skill into the user skill directory.")
    bootstrap.add_argument("--dry-run", action="store_true", help="Preview without writing files.")
    bootstrap.add_argument("--force", action="store_true", help="Overwrite an existing user skill.")
    bootstrap.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    guidance = subparsers.add_parser("setup-codex-guidance", help="Add or remove global Codex guidance for agent-skill-router.")
    guidance.add_argument("--dry-run", action="store_true", help="Preview without writing files.")
    guidance.add_argument("--remove", action="store_true", help="Remove the managed guidance section.")
    guidance.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")

    install = subparsers.add_parser("install-skill", help="Preview or install an online skill candidate after confirmation.")
    install.add_argument("--url", default=None, help="GitHub repository URL.")
    install.add_argument("--candidate-id", type=int, default=None, help="1-based candidate id from a discovery result.")
    install.add_argument("--from-discovery", default=None, help="Discovery JSON file containing online_candidates.")
    install.add_argument("--skill-path", default=None, help="Select a specific SKILL.md path when a repository contains multiple skills.")
    install.add_argument("--target", choices=["user", "repo"], default="user", help="Install target.")
    install.add_argument("--dry-run", action="store_true", help="Preview without writing to the target.")
    install.add_argument("--yes", action="store_true", help="Confirm installation non-interactively.")
    install.add_argument("--force", action="store_true", help="Overwrite an existing installed skill.")
    install.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    if args.command == "scan":
        result = scan_capabilities(root).to_dict()
        _print_json(result) if args.json else print(_render_scan(result))
        return 0
    if args.command == "detect":
        scan = scan_capabilities(root)
        result = detect_project(root, scan).to_dict()
        _print_json(result) if args.json else print(f"Project type: {result['primary_type']}")
        return 0
    if args.command == "recommend":
        if args.online:
            result = discover_capabilities(root, task=args.task, online=True, no_cache=args.no_cache).to_dict()
            if args.json:
                _print_json(result)
            else:
                print(_render_discover(result))
            return 0
        scan = scan_capabilities(root)
        detection = detect_project(root, scan)
        recs = [rec.to_dict() for rec in recommend_capabilities(detection, scan, task=args.task)]
        if args.json:
            _print_json(recs)
        else:
            for rec in recs:
                status = "already installed" if rec["already_installed"] else "recommended"
                print(f"- {rec['name']} [{rec['category']}] {status}: {rec['why']}")
                print(f"  matched_reason: {rec['matched_reason']}")
                print(f"  missing_capability: {rec['missing_capability']}")
                print(f"  beginner_friendly: {rec['beginner_friendly']}")
        return 0
    if args.command == "discover":
        result = discover_capabilities(root, task=args.task, online=args.online, no_cache=args.no_cache).to_dict()
        if args.output:
            Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            print(f"Wrote {args.output}")
        elif args.json:
            _print_json(result)
        else:
            print(_render_discover(result))
        return 0
    if args.command == "select":
        result = _selection_data(root, task=args.task)
        _print_json(result) if args.json else print(_render_select(result))
        return 0
    if args.command == "activate":
        if args.online:
            discovery = discover_capabilities(root, task=args.task, online=True, no_cache=args.no_cache)
            if discovery.local_selected_skills:
                plan = _activation_plan(root, task=args.task)
                payload = plan.to_dict()
                markdown = render_activation_markdown(plan)
            elif discovery.online_candidates:
                payload = discovery.to_dict()
                markdown = render_online_activation_markdown(discovery, task=args.task)
            else:
                payload = discovery.to_dict()
                markdown = render_online_activation_markdown(discovery, task=args.task)
            if args.json:
                if args.output:
                    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
                    print(f"Wrote {args.output}")
                else:
                    _print_json(payload)
                return 0
            if args.output:
                Path(args.output).write_text(markdown, encoding="utf-8")
                print(f"Wrote {args.output}")
            else:
                print(markdown, end="")
            return 0
        plan = _activation_plan(root, task=args.task)
        if args.json:
            result = plan.to_dict()
            if args.output:
                Path(args.output).write_text(
                    json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
                print(f"Wrote {args.output}")
            else:
                _print_json(result)
            return 0
        markdown = render_activation_markdown(plan)
        if args.output:
            Path(args.output).write_text(markdown, encoding="utf-8")
            print(f"Wrote {args.output}")
        else:
            print(markdown, end="")
        return 0
    if args.command == "report":
        if args.json:
            result = _report_data(root, task=args.task)
            if args.output:
                Path(args.output).write_text(
                    json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
                print(f"Wrote {args.output}")
            else:
                _print_json(result)
            return 0
        text = _markdown_report(root, task=args.task)
        if args.output:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"Wrote {args.output}")
        else:
            print(text, end="")
        return 0
    if args.command == "risk":
        result = assess_risk(args.path).to_dict()
        if args.json:
            _print_json(result)
        else:
            print(f"Risk: {result['level']}")
            for finding in result["findings"]:
                line = f":{finding['line']}" if finding["line"] else ""
                print(f"- [{finding['severity']}] {finding['rule_id']} {finding['file']}{line}: {finding['reason']}")
            print(f"Recommendation: {result['recommendation']}")
        return 0
    if args.command == "doctor":
        result = run_doctor(root).to_dict()
        if args.json:
            _print_json(result)
        else:
            print(_render_doctor(result))
        return 0
    if args.command == "bootstrap":
        result = bootstrap_skill(root, dry_run=args.dry_run, force=args.force).to_dict()
        if args.json:
            _print_json(result)
        else:
            print(f"{result['status']}: {result['message']}")
            print(f"source: {result['source']}")
            print(f"target: {result['target']}")
        return 0
    if args.command == "setup-codex-guidance":
        result = setup_codex_guidance(dry_run=args.dry_run, remove=args.remove).to_dict()
        if args.json:
            _print_json(result)
        else:
            print(f"{result['status']}: {result['message']}")
            print(f"path: {result['path']}")
        return 0
    if args.command == "install-skill":
        try:
            result_obj = install_skill(
                url=args.url,
                candidate_id=args.candidate_id,
                from_discovery=args.from_discovery,
                skill_path=args.skill_path,
                target=args.target,
                repo_root=root,
                dry_run=args.dry_run,
                yes=args.yes,
                force=args.force,
            )
            result = result_obj.to_dict()
        except Exception as exc:
            result = {"status": "error", "message": str(exc)}
            if args.json:
                _print_json(result)
            else:
                print(f"error: {exc}")
            return 2
        if args.json:
            _print_json(result)
        else:
            print(f"{result['status']}: {result['message']}")
            print(f"candidate: {result['candidate']['name']}")
            print(f"selected SKILL.md: {result['selected_skill_path']}")
            print(f"install target: {result['install_target']}")
            print(f"risk: {result['risk_level']}")
            print("files:")
            for file in result["files"]:
                print(f"- {file}")
            print("next steps:")
            for step in result["next_steps"]:
                print(f"- {step}")
        return 0 if result["status"] in {"dry-run", "installed", "exists"} else 1
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
