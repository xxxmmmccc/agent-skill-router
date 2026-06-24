from __future__ import annotations

import os
import site
import shutil
import sys
import sysconfig
from importlib.util import find_spec
from pathlib import Path

from .bootstrap import skill_directory_digest
from .models import DoctorResult
from .online import default_cache_path


def codex_home_path() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()


def python_scripts_dir(home: str | Path | None = None) -> Path:
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else user_home / "AppData" / "Roaming"
        version_dir = f"Python{sys.version_info.major}{sys.version_info.minor}"
        candidates = [
            Path(sysconfig.get_path("scripts") or ""),
            Path(site.getuserbase()) / version_dir / "Scripts",
            base / "Python" / version_dir / "Scripts",
        ]
        unique = list(dict.fromkeys(path for path in candidates if str(path)))
        for path in unique:
            if (path / "agent-skill-router.exe").exists():
                return path
        for path in unique:
            if path.is_dir():
                return path
        return unique[0]
    scripts = sysconfig.get_path("scripts") or ""
    return Path(scripts).expanduser()


def path_contains(directory: Path) -> bool:
    target = str(directory).rstrip("\\/").casefold()
    for item in os.environ.get("PATH", "").split(os.pathsep):
        if item.rstrip("\\/").casefold() == target:
            return True
    return False


def path_fix_command(directory: Path) -> str:
    if os.name == "nt":
        escaped = str(directory).replace("'", "''")
        return (
            "$old = [Environment]::GetEnvironmentVariable('Path', 'User'); "
            f"[Environment]::SetEnvironmentVariable('Path', \"$old;{escaped}\", 'User')"
        )
    return f'export PATH="$PATH:{directory}"'


def run_doctor(root: str | Path = ".", home: str | Path | None = None) -> DoctorResult:
    project_root = Path(root).resolve()
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    codex_home = codex_home_path()
    user_skill_dir = user_home / ".agents" / "skills" / "agent-skill-router"
    repo_skill_dir = project_root / "skills" / "agent-skill-router"
    cli_available = shutil.which("agent-skill-router") is not None
    module_available = find_spec("agent_skill_router") is not None
    git_available = shutil.which("git") is not None
    codex_can_discover = (user_skill_dir / "SKILL.md").exists() or (repo_skill_dir / "SKILL.md").exists()
    source_digest = skill_directory_digest(repo_skill_dir)
    user_digest = skill_directory_digest(user_skill_dir)
    update_available = (
        source_digest != user_digest if source_digest is not None and user_digest is not None else None
    )
    scripts_dir = python_scripts_dir(user_home)
    scripts_in_path = path_contains(scripts_dir)
    fallback = "py -m agent_skill_router.cli"
    command_prefix = "agent-skill-router" if cli_available else fallback
    recommended_steps = [
        f"{command_prefix} bootstrap",
        f"{command_prefix} setup-codex-guidance",
        "Restart Codex",
        f'{command_prefix} activate --task "write a software testing report"',
    ]
    recommended = f"Run {command_prefix} bootstrap, then setup-codex-guidance."
    if user_skill_dir.exists() and (codex_home / "AGENTS.md").exists():
        recommended = f"Ready. Run {command_prefix} select or activate for a task."
        recommended_steps = [
            f'{command_prefix} activate --task "write a software testing report"',
        ]
    if update_available:
        recommended_steps.insert(0, f"{command_prefix} bootstrap --force")
    return DoctorResult(
        codex_home=str(codex_home),
        codex_home_detected=codex_home.exists(),
        codex_agents_md_exists=(codex_home / "AGENTS.md").exists(),
        installed_as_user_skill=(user_skill_dir / "SKILL.md").exists(),
        installed_as_repo_skill=(repo_skill_dir / "SKILL.md").exists(),
        cli_command_available=cli_available,
        python_module_available=module_available,
        git_available=git_available,
        github_token_detected=bool(os.environ.get("GITHUB_TOKEN")),
        online_cache_location=str(default_cache_path()),
        recommended_next_step=recommended,
        codex_can_discover_skill=codex_can_discover,
        fallback_command=fallback,
        scripts_dir=str(scripts_dir),
        scripts_dir_in_path=scripts_in_path,
        path_fix_command=path_fix_command(scripts_dir),
        git_blocking=False,
        git_impact=["GitHub publishing", "git clone", "git-based install flows"],
        recommended_next_steps=recommended_steps,
        user_skill_update_available=update_available,
    )
