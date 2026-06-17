from __future__ import annotations

import shutil
from pathlib import Path

from .models import BootstrapResult


def bootstrap_skill(
    root: str | Path = ".",
    home: str | Path | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> BootstrapResult:
    project_root = Path(root).resolve()
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    source = project_root / "skills" / "agent-skill-router"
    target = user_home / ".agents" / "skills" / "agent-skill-router"
    if not (source / "SKILL.md").exists():
        return BootstrapResult("missing-source", str(source), str(target), dry_run, force, "Source skill not found.")
    if target.exists() and not force:
        return BootstrapResult("exists", str(source), str(target), dry_run, force, "User skill already exists; not overwriting.")
    if dry_run:
        status = "would-overwrite" if target.exists() else "would-install"
        return BootstrapResult(status, str(source), str(target), dry_run, force, "Dry run only; no files written.")
    if target.exists() and force:
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    return BootstrapResult("installed", str(source), str(target), dry_run, force, "Installed agent-skill-router user skill.")

