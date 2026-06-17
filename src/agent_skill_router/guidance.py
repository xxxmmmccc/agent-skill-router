from __future__ import annotations

import re
from pathlib import Path

from .doctor import codex_home_path
from .models import GuidanceSetupResult

START = "<!-- agent-skill-router:start -->"
END = "<!-- agent-skill-router:end -->"
SECTION = f"""{START}
## Agent Skill Router Guidance

Before starting a coding task, consider whether a local AI agent skill, agent instruction, MCP tool, or project-specific workflow could improve the result.

When a task may benefit from a reusable workflow, use `agent-skill-router` to:
1. scan local skills and agents;
2. select the best local skill for the current project and task;
3. activate the selected skill by reading and following its `SKILL.md`;
4. if no local skill is suitable and the user explicitly allows online discovery, search GitHub or skill catalogs for the closest real skill;
5. ask for user confirmation before installing any third-party skill;
6. if the user declines installation, continue completing the original task using Codex's normal capabilities.

Never install or run third-party skill scripts without explicit user approval.
Never upload source code or sensitive files for online discovery.
{END}
"""


def setup_codex_guidance(
    codex_home: str | Path | None = None,
    dry_run: bool = False,
    remove: bool = False,
) -> GuidanceSetupResult:
    home = Path(codex_home).expanduser() if codex_home is not None else codex_home_path()
    path = home / "AGENTS.md"
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    pattern = re.compile(rf"\n?{re.escape(START)}.*?{re.escape(END)}\n?", re.S)
    has_section = bool(pattern.search(content))
    if remove:
        if not has_section:
            return GuidanceSetupResult("unchanged", str(path), dry_run, remove, "Managed section not present.")
        new_content = pattern.sub("\n", content).strip() + "\n"
        if not dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new_content, encoding="utf-8")
        return GuidanceSetupResult("removed", str(path), dry_run, remove, "Removed managed guidance section.")
    if has_section:
        return GuidanceSetupResult("unchanged", str(path), dry_run, remove, "Managed guidance already present.")
    new_content = (content.rstrip() + "\n\n" if content.strip() else "") + SECTION
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new_content, encoding="utf-8")
    return GuidanceSetupResult("updated", str(path), dry_run, remove, "Added managed guidance section.")

