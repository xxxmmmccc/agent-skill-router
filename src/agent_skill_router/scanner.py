from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from .models import Capability, ProjectFile, ScanResult

PROJECT_SKILL_DIRS = [
    ".agents/skills",
    ".codex/skills",
    ".github/skills",
    ".claude/skills",
]
USER_SKILL_DIRS = [
    ".agents/skills",
    ".codex/skills",
    ".copilot/skills",
]
PROJECT_AGENT_DIRS = [
    ".agents/agents",
    ".github/agents",
    ".claude/agents",
]
USER_AGENT_DIRS = [
    ".agents/agents",
]
INSTRUCTION_FILES = {
    "AGENTS.md": "agents",
    "CLAUDE.md": "claude",
    "GEMINI.md": "gemini",
    ".github/copilot-instructions.md": "copilot",
    ".cursorrules": "cursor",
    ".windsurfrules": "windsurf",
}
INSTRUCTION_DIRS = {
    ".cursor/rules": "cursor-rules",
}
PROJECT_MCP_FILES = {
    ".mcp.json": "mcp",
    "mcp.json": "mcp",
    ".cursor/mcp.json": "cursor-mcp",
    ".vscode/mcp.json": "vscode-mcp",
}
USER_MCP_PATHS = {
    ".codex/config.toml": "codex-config",
    ".config/claude": "claude-config",
    ".config/codex": "codex-config",
}
PROJECT_MARKERS = {
    "package.json": "package-json",
    "pyproject.toml": "pyproject",
    "requirements.txt": "requirements",
    "uv.lock": "uv-lock",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "Dockerfile": "dockerfile",
    "docker-compose.yml": "docker-compose",
    "README.md": "readme",
    ".github/workflows": "github-actions",
    "tests": "tests",
    "docs": "docs",
    "notebooks": "notebooks",
}


def parse_skill_frontmatter(text: str) -> dict[str, Any]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = yaml.safe_load(parts[1]) or {}
    return data if isinstance(data, dict) else {}


def _safe_read_frontmatter(path: Path) -> dict[str, Any]:
    try:
        return parse_skill_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return {}


def _scan_capability_dir(base: Path, location_type: str, kind: str, marker: str) -> list[Capability]:
    if not base.exists() or not base.is_dir():
        return []
    found: list[Capability] = []
    for capability_file in sorted(base.glob(f"*/{marker}")):
        metadata = _safe_read_frontmatter(capability_file)
        name = str(metadata.get("name") or capability_file.parent.name)
        found.append(
            Capability(
                name=name,
                kind=kind,
                path=str(capability_file),
                location_type=location_type,
                metadata=metadata,
            )
        )
    return found


def _dedupe_capabilities(items: list[Capability]) -> list[Capability]:
    unique: list[Capability] = []
    seen: set[str] = set()
    for item in items:
        key = str(Path(item.path).resolve()).casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def scan_capabilities(root: str | Path = ".", home: str | Path | None = None) -> ScanResult:
    project_root = Path(root).resolve()
    user_home = Path(home).expanduser().resolve() if home is not None else Path.home()
    skills: list[Capability] = []
    instruction_files: list[Capability] = []
    mcp_configs: list[Capability] = []
    project_files: list[ProjectFile] = []

    for rel in PROJECT_SKILL_DIRS:
        skills.extend(_scan_capability_dir(project_root / rel, "project", "skill", "SKILL.md"))
    for rel in USER_SKILL_DIRS:
        skills.extend(_scan_capability_dir(user_home / rel, "user", "skill", "SKILL.md"))
    codex_home = Path(os.environ.get("CODEX_HOME", user_home / ".codex")).expanduser()
    skills.extend(_scan_capability_dir(codex_home / "skills", "user", "skill", "SKILL.md"))
    for rel in PROJECT_AGENT_DIRS:
        skills.extend(_scan_capability_dir(project_root / rel, "project", "agent", "AGENT.md"))
    for rel in USER_AGENT_DIRS:
        skills.extend(_scan_capability_dir(user_home / rel, "user", "agent", "AGENT.md"))

    for rel, kind in INSTRUCTION_FILES.items():
        path = project_root / rel
        if path.exists() and path.is_file():
            instruction_files.append(Capability(path.stem, kind, str(path), "project", {}))
    for rel, kind in INSTRUCTION_DIRS.items():
        path = project_root / rel
        if path.exists() and path.is_dir():
            for item in sorted(path.glob("*")):
                if item.is_file():
                    instruction_files.append(Capability(item.stem, kind, str(item), "project", {}))

    for rel, kind in PROJECT_MCP_FILES.items():
        path = project_root / rel
        if path.exists():
            mcp_configs.append(Capability(path.name, kind, str(path), "project", {}))
    for rel, kind in USER_MCP_PATHS.items():
        path = user_home / rel
        if path.exists():
            mcp_configs.append(Capability(path.name, kind, str(path), "user", {}))

    for rel, kind in PROJECT_MARKERS.items():
        path = project_root / rel
        if path.exists():
            project_files.append(ProjectFile(kind=kind, path=str(path)))

    return ScanResult(
        root=str(project_root),
        skills=_dedupe_capabilities(skills),
        instruction_files=instruction_files,
        mcp_configs=mcp_configs,
        project_files=project_files,
    )
