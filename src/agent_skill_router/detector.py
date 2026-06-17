from __future__ import annotations

import json
from pathlib import Path

from .models import DetectionResult, ScanResult

PROJECT_TYPES = [
    "web-frontend",
    "node-backend",
    "python-package",
    "python-data",
    "machine-learning",
    "documentation",
    "academic-report",
    "slides-presentation",
    "software-testing",
    "devops",
    "unknown",
]


def _read_text(path: Path, limit: int = 100_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def _package_json_dependencies(path: Path) -> set[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    deps: set[str] = set()
    for key in ("dependencies", "devDependencies"):
        values = data.get(key, {})
        if isinstance(values, dict):
            deps.update(values)
    return deps


def detect_project(root: str | Path, scan: ScanResult) -> DetectionResult:
    project_root = Path(root).resolve()
    scores = {kind: 0.0 for kind in PROJECT_TYPES if kind != "unknown"}
    evidence: list[str] = []
    marker_kinds = {item.kind for item in scan.project_files}

    if "package-json" in marker_kinds:
        deps = _package_json_dependencies(project_root / "package.json")
        frontend_deps = {"react", "vue", "svelte", "next", "nuxt", "vite", "@vitejs/plugin-react"}
        backend_deps = {"express", "fastify", "koa", "nestjs", "@nestjs/core", "hapi"}
        if deps & frontend_deps:
            scores["web-frontend"] += 4
            evidence.append("package.json contains frontend framework dependencies")
        if deps & backend_deps:
            scores["node-backend"] += 4
            evidence.append("package.json contains Node backend dependencies")
        if not deps & frontend_deps and not deps & backend_deps:
            scores["node-backend"] += 1
            evidence.append("package.json exists")

    if {"pyproject", "requirements", "uv-lock"} & marker_kinds:
        scores["python-package"] += 3
        evidence.append("Python packaging files exist")
        req_text = _read_text(project_root / "requirements.txt") + _read_text(project_root / "pyproject.toml")
        lowered = req_text.lower()
        if any(name in lowered for name in ("pandas", "numpy", "jupyter", "polars", "matplotlib")):
            scores["python-data"] += 4
            evidence.append("Python data dependencies found")
        if any(name in lowered for name in ("torch", "tensorflow", "scikit-learn", "transformers", "keras")):
            scores["machine-learning"] += 5
            evidence.append("Machine learning dependencies found")

    if "readme" in marker_kinds or "docs" in marker_kinds:
        scores["documentation"] += 2
        evidence.append("README or docs directory exists")
    if (project_root / "paper.md").exists() or (project_root / "thesis.md").exists():
        scores["academic-report"] += 4
        evidence.append("Academic report marker exists")
    if list(project_root.glob("*.pptx")) or list(project_root.glob("*.odp")):
        scores["slides-presentation"] += 4
        evidence.append("Presentation files exist")
    if "tests" in marker_kinds:
        scores["software-testing"] += 3
        evidence.append("tests directory exists")
    if {"dockerfile", "docker-compose"} & marker_kinds:
        scores["devops"] += 4
        evidence.append("Docker markers exist")
    if "github-actions" in marker_kinds:
        scores["devops"] += 2
        evidence.append("CI markers exist")

    primary = max(scores, key=scores.get) if scores else "unknown"
    if scores.get(primary, 0) <= 0:
        primary = "unknown"
    return DetectionResult(primary_type=primary, scores=scores | {"unknown": 0.0}, evidence=evidence)
