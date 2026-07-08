from __future__ import annotations

import base64
import json
import re
import shutil
import sys
import tempfile
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from .models import InstallCandidate, InstallResult
from .providers.github_provider import GITHUB_API, GitHubProvider
from .risk import assess_risk

MAX_FILES = 500
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
MAX_DEPTH = 12


class DownloadLimitExceeded(RuntimeError):
    pass


class DownloadIncomplete(RuntimeError):
    pass


@dataclass
class _DownloadBudget:
    file_count: int = 0
    total_bytes: int = 0
    files: list[str] = field(default_factory=list)


def install_skill(
    url: str | None = None,
    candidate_id: int | None = None,
    from_discovery: str | Path | None = None,
    skill_path: str | None = None,
    target: str = "user",
    home: str | Path | None = None,
    repo_root: str | Path = ".",
    dry_run: bool = False,
    yes: bool = False,
    force: bool = False,
    provider: GitHubProvider | None = None,
    interactive: bool | None = None,
) -> InstallResult:
    provider = provider or GitHubProvider()
    candidate_url = _resolve_candidate_url(url, candidate_id, from_discovery)
    owner, repo = _parse_github_url(candidate_url)
    repo_meta = _repo_meta(provider, owner, repo)
    full_name = repo_meta.get("full_name") or f"{owner}/{repo}"
    branch = repo_meta.get("default_branch") or "main"
    skill_paths = _find_skill_paths(provider, full_name, branch)
    if not skill_paths:
        candidate = InstallCandidate(candidate_id or 1, full_name, candidate_url, [])
        return InstallResult("no-skill-found", candidate, "", [], "", "unknown", [], "No SKILL.md found.", [])
    candidate = InstallCandidate(candidate_id or 1, full_name, candidate_url, skill_paths)
    if skill_path is None and len(skill_paths) > 1:
        return InstallResult(
            "skill-selection-required",
            candidate,
            "",
            [],
            "",
            "unknown",
            [],
            "Multiple skills were found. Re-run with --skill-path using one of the listed paths.",
            [f"Choose one of: {', '.join(skill_paths)}"],
        )
    if skill_path is not None and skill_path not in skill_paths:
        raise ValueError(f"--skill-path must be one of: {', '.join(skill_paths)}")
    selected = skill_path or skill_paths[0]
    skill_name = _skill_name(full_name, selected)
    install_target = _target_dir(target, skill_name, home, repo_root)

    with tempfile.TemporaryDirectory(prefix="agent-skill-router-install-") as tmp:
        temp_dir = Path(tmp) / skill_name
        try:
            files = _download_skill(provider, full_name, branch, selected, temp_dir)
        except DownloadLimitExceeded as exc:
            return InstallResult(
                "download-limits-exceeded",
                candidate,
                selected,
                [],
                str(install_target),
                "unknown",
                [str(exc)],
                "Skill download exceeded conservative safety limits; nothing was installed.",
                ["Inspect the repository manually or choose a smaller skill folder."],
            )
        except DownloadIncomplete as exc:
            return InstallResult(
                "download-failed",
                candidate,
                selected,
                [],
                str(install_target),
                "unknown",
                [str(exc)],
                "Skill download was incomplete; nothing was installed.",
                ["Retry the preview later or inspect the repository manually."],
            )
        downloaded_skill = temp_dir / "SKILL.md"
        if not downloaded_skill.is_file() or downloaded_skill.stat().st_size == 0:
            return InstallResult(
                "download-failed",
                candidate,
                selected,
                files,
                str(install_target),
                "unknown",
                ["Downloaded skill is missing a non-empty SKILL.md."],
                "Skill download was incomplete; nothing was installed.",
                ["Retry the preview later or inspect the repository manually."],
            )
        risk = assess_risk(temp_dir)
        summary = [finding.reason for finding in risk.findings]
        if dry_run:
            return InstallResult(
                "dry-run",
                candidate,
                selected,
                files,
                str(install_target),
                risk.level,
                summary,
                "Dry run only; no files written.",
                _next_steps(str(install_target)),
            )
        if install_target.exists() and not force:
            return InstallResult("exists", candidate, selected, files, str(install_target), risk.level, summary, "Target exists; not overwriting.", _next_steps(str(install_target)))
        if not yes:
            can_prompt = sys.stdin.isatty() if interactive is None else interactive
            if not can_prompt:
                return InstallResult("needs-confirmation", candidate, selected, files, str(install_target), risk.level, summary, "User confirmation required. Re-run with --yes after preview.", _next_steps(str(install_target)))
            unique_summary = list(dict.fromkeys(summary))
            risk_text = "; ".join(unique_summary) if unique_summary else risk.recommendation
            answer = input(
                f"Risk: {risk.level}. Findings: {risk_text}\n"
                f"Install {full_name} to {install_target}? Type 'yes' to continue: "
            )
            if answer.strip().lower() != "yes":
                return InstallResult("declined", candidate, selected, files, str(install_target), risk.level, summary, "User declined installation.", _next_steps(str(install_target)))
        if install_target.exists() and force:
            shutil.rmtree(install_target)
        install_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(temp_dir, install_target)
        return InstallResult("installed", candidate, selected, files, str(install_target), risk.level, summary, "Installed skill. Restart Codex or rerun activate.", _next_steps(str(install_target)))


def _resolve_candidate_url(url: str | None, candidate_id: int | None, from_discovery: str | Path | None) -> str:
    if candidate_id is not None and candidate_id <= 0:
        raise ValueError("--candidate-id must be a positive integer")
    if candidate_id and from_discovery is None and url is None and Path("discovery.json").exists():
        from_discovery = Path("discovery.json")
    if from_discovery:
        data = json.loads(Path(from_discovery).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("online_candidates"), list):
            raise ValueError("Discovery JSON must contain an online_candidates list")
        candidates = data["online_candidates"]
        index = (candidate_id or 1) - 1
        if index >= len(candidates):
            raise ValueError(f"Discovery contains {len(candidates)} candidate(s); candidate id {index + 1} is out of range")
        item = candidates[index]
        if not isinstance(item, dict) or not isinstance(item.get("url"), str) or not item["url"].strip():
            raise ValueError(f"Discovery candidate {index + 1} does not contain a valid URL")
        return item["url"]
    if not url:
        raise ValueError("--url or --from-discovery is required")
    return url


def _parse_github_url(url: str) -> tuple[str, str]:
    ssh_match = re.fullmatch(r"git@github\.com:(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?", url.strip())
    if ssh_match:
        return ssh_match.group("owner"), ssh_match.group("repo")
    candidate = url.strip()
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    parsed = urllib.parse.urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"github.com", "www.github.com"}:
        raise ValueError("Only GitHub repository URLs are supported in this version.")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise ValueError("Only GitHub repository URLs are supported in this version.")
    return parts[0], parts[1].removesuffix(".git")


def _repo_meta(provider: GitHubProvider, owner: str, repo: str) -> dict[str, Any]:
    payload, _ = provider.client.get_json(f"{GITHUB_API}/repos/{owner}/{repo}")
    return payload


def _find_skill_paths(provider: GitHubProvider, full_name: str, branch: str) -> list[str]:
    return provider.find_skill_paths(full_name, branch)


def _download_skill(provider: GitHubProvider, full_name: str, branch: str, selected_skill_path: str, target: Path) -> list[str]:
    budget = _DownloadBudget()
    target.mkdir(parents=True, exist_ok=True)
    if selected_skill_path == "SKILL.md":
        for path in ("SKILL.md", "scripts", "references", "assets"):
            _download_path(provider, full_name, branch, path, target, base="", budget=budget)
    else:
        folder = str(Path(selected_skill_path).parent).replace("\\", "/")
        _download_path(provider, full_name, branch, folder, target, base=folder, budget=budget)
    return sorted(budget.files)


def _download_path(
    provider: GitHubProvider,
    full_name: str,
    branch: str,
    remote_path: str,
    target: Path,
    base: str,
    budget: _DownloadBudget,
    depth: int = 0,
) -> None:
    if depth > MAX_DEPTH:
        raise DownloadLimitExceeded(f"download depth exceeds {MAX_DEPTH}")
    try:
        payload, _ = provider.client.get_json(f"{GITHUB_API}/repos/{full_name}/contents/{urllib.parse.quote(remote_path)}?ref={urllib.parse.quote(branch)}")
    except Exception:
        if remote_path.endswith("SKILL.md"):
            raise DownloadIncomplete(f"required file could not be downloaded: {remote_path}")
        return
    if isinstance(payload, list):
        for item in payload:
            item_path = item.get("path") or item.get("name")
            if item.get("type") == "dir":
                _download_path(provider, full_name, branch, item_path, target, base=base, budget=budget, depth=depth + 1)
            elif item.get("type") == "file":
                _download_path(provider, full_name, branch, item_path, target, base=base, budget=budget, depth=depth + 1)
        return
    if isinstance(payload, dict) and payload.get("type", "file") == "file":
        _write_file_item(payload, target, base, budget)


def _write_file_item(item: dict[str, Any], target: Path, base: str, budget: _DownloadBudget) -> None:
    remote_path = str(item.get("path") or item.get("name") or "").replace("\\", "/")
    normalized = PurePosixPath(remote_path)
    if not remote_path or normalized.is_absolute() or ".." in normalized.parts:
        raise DownloadIncomplete("download contained an unsafe file path")
    if base:
        prefix = base.rstrip("/") + "/"
        if not remote_path.startswith(prefix):
            raise DownloadIncomplete("downloaded file escaped the selected skill folder")
        remote_path = remote_path[len(prefix) :]
    rel = Path(*PurePosixPath(remote_path).parts)
    if "content" not in item:
        raise DownloadIncomplete(f"downloaded file has no inline content: {remote_path}")
    content = item.get("content", "")
    data = base64.b64decode(content) if item.get("encoding") == "base64" else str(content).encode("utf-8")
    if len(data) > MAX_FILE_BYTES:
        raise DownloadLimitExceeded(f"file exceeds {MAX_FILE_BYTES} bytes: {remote_path}")
    if budget.file_count + 1 > MAX_FILES:
        raise DownloadLimitExceeded(f"file count exceeds {MAX_FILES}")
    if budget.total_bytes + len(data) > MAX_TOTAL_BYTES:
        raise DownloadLimitExceeded(f"download exceeds {MAX_TOTAL_BYTES} total bytes")
    out = target / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    budget.file_count += 1
    budget.total_bytes += len(data)
    budget.files.append(str(rel).replace("\\", "/"))


def _skill_name(full_name: str, selected_path: str) -> str:
    if selected_path == "SKILL.md":
        return full_name.split("/")[-1].lower().replace("_", "-")
    return Path(selected_path).parent.name.lower().replace("_", "-")


def _target_dir(target: str, skill_name: str, home: str | Path | None, repo_root: str | Path) -> Path:
    if target == "repo":
        return Path(repo_root).resolve() / ".agents" / "skills" / skill_name
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    return user_home / ".agents" / "skills" / skill_name


def _next_steps(target: str) -> list[str]:
    return [
        f"Run: agent-skill-router risk {target}",
        "Restart Codex or rerun: agent-skill-router activate --task \"...\"",
    ]
