from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _ensure_src_on_path() -> None:
    current = Path(__file__).resolve()
    repo_root = current.parents[3]
    src = repo_root / "src"
    if src.exists():
        sys.path.insert(0, str(src))


def main() -> int:
    _ensure_src_on_path()
    from agent_skill_router.scanner import scan_capabilities

    parser = argparse.ArgumentParser(description="Scan local AI agent capabilities.")
    parser.add_argument("--root", default=".", help="Project root to scan.")
    parser.add_argument("--json", action="store_true", help="Emit JSON.")
    args = parser.parse_args()

    result = scan_capabilities(args.root).to_dict()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"Scanned: {result['root']}")
        print(f"Skills: {len(result['skills'])}")
        print(f"Instruction files: {len(result['instruction_files'])}")
        print(f"MCP configs: {len(result['mcp_configs'])}")
        print(f"Project markers: {len(result['project_files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

