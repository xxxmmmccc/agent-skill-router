from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from .models import BootstrapResult


def skill_directory_digest(path: Path) -> str | None:
    if not (path / "SKILL.md").is_file():
        return None
    digest = hashlib.sha256()
    try:
        for item in sorted(candidate for candidate in path.rglob("*") if candidate.is_file()):
            digest.update(item.relative_to(path).as_posix().encode("utf-8"))
            digest.update(item.read_bytes())
    except OSError:
        return None
    return digest.hexdigest()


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
    source_skill = source / "SKILL.md"
    target_skill = target / "SKILL.md"
    if target_skill.exists() and not force:
        source_digest = skill_directory_digest(source)
        target_digest = skill_directory_digest(target)
        update_available = bool(source_digest and target_digest and source_digest != target_digest)
        message = "agent-skill-router is already installed as a user skill"
        if update_available:
            message += "; a different source version is available, use bootstrap --force to update"
        return BootstrapResult(
            "ok",
            str(source),
            str(target),
            dry_run,
            force,
            message,
            already_installed=True,
            update_available=update_available,
        )
    if not source_skill.exists():
        return BootstrapResult("missing-source", str(source), str(target), dry_run, force, "Source skill not found.")
    if dry_run:
        status = "would-overwrite" if target.exists() else "would-install"
        return BootstrapResult(status, str(source), str(target), dry_run, force, "Dry run only; no files written.")
    if target.exists() and force:
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    return BootstrapResult("installed", str(source), str(target), dry_run, force, "Installed agent-skill-router user skill.")
