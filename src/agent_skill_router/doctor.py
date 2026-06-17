from __future__ import annotations

import os
import shutil
from importlib.util import find_spec
from pathlib import Path

from .models import DoctorResult
from .online import default_cache_path


def codex_home_path() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()


def run_doctor(root: str | Path = ".", home: str | Path | None = None) -> DoctorResult:
    project_root = Path(root).resolve()
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    codex_home = codex_home_path()
    user_skill_dir = user_home / ".agents" / "skills" / "agent-skill-router"
    repo_skill_dir = project_root / "skills" / "agent-skill-router"
    cli_available = shutil.which("agent-skill-router") is not None
    module_available = find_spec("agent_skill_router") is not None
    git_available = shutil.which("git") is not None
    recommended = "Run agent-skill-router bootstrap, then setup-codex-guidance."
    if user_skill_dir.exists() and (codex_home / "AGENTS.md").exists():
        recommended = "Ready. Run agent-skill-router select or activate for a task."
    return DoctorResult(
        codex_home=str(codex_home),
        codex_home_detected=codex_home.exists(),
        codex_agents_md_exists=(codex_home / "AGENTS.md").exists(),
        installed_as_user_skill=user_skill_dir.exists(),
        installed_as_repo_skill=repo_skill_dir.exists(),
        cli_command_available=cli_available,
        python_module_available=module_available,
        git_available=git_available,
        github_token_detected=bool(os.environ.get("GITHUB_TOKEN")),
        online_cache_location=str(default_cache_path()),
        recommended_next_step=recommended,
    )
