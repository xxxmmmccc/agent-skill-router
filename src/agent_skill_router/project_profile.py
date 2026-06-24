from __future__ import annotations

import json
import re
from pathlib import Path

from .matching import task_tokens
from .models import DetectionResult, ProjectProfile, ScanResult

SENSITIVE_NAMES = {".env", "id_rsa", "id_ed25519", "token", "credentials", "credential"}


def _safe_rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def _read_small(path: Path, limit: int = 80_000) -> str:
    if path.name in SENSITIVE_NAMES:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def _dedupe(values) -> list[str]:
    return sorted({str(value).lower() for value in values if value})


def _package_json_deps(path: Path) -> set[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    deps: set[str] = set()
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        value = data.get(key, {})
        if isinstance(value, dict):
            deps.update(value)
    return {dep.lower() for dep in deps}


def _python_deps(root: Path) -> set[str]:
    deps: set[str] = set()
    for line in _read_small(root / "requirements.txt").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name = re.split(r"[<>=!~;\[]", line, maxsplit=1)[0].strip().lower()
        if name:
            deps.add(name)
    pyproject = _read_small(root / "pyproject.toml")
    for match in re.finditer(r"dependencies\s*=\s*\[(.*?)\]", pyproject, re.I | re.S):
        for dep in re.findall(r"['\"]([^'\"]+)['\"]", match.group(1)):
            name = re.split(r"[<>=!~;\[]", dep, maxsplit=1)[0].strip().lower()
            if name:
                deps.add(name)
    normalized = set(deps)
    if "scikit-learn" in deps or "sklearn" in deps:
        normalized.add("sklearn")
    return normalized


def _task_words(task: str | None) -> set[str]:
    words = task_tokens(task)
    if {"ml", "model", "sklearn", "torch"} & words:
        words.add("machine-learning")
    return words


def _has_source_file(root: Path, suffixes: tuple[str, ...]) -> bool:
    if any(any(root.glob(f"*{suffix}")) for suffix in suffixes):
        return True
    for directory_name in ("src", "app", "lib", "tests"):
        directory = root / directory_name
        if directory.is_dir() and any(any(directory.rglob(f"*{suffix}")) for suffix in suffixes):
            return True
    return False


def build_project_profile(
    root: str | Path,
    scan: ScanResult,
    detection: DetectionResult,
    task: str | None = None,
) -> ProjectProfile:
    project_root = Path(root).resolve()
    important_files = [_safe_rel(Path(item.path), project_root) for item in scan.project_files if Path(item.path).is_file()]
    directory_signals = [_safe_rel(Path(item.path), project_root) for item in scan.project_files if Path(item.path).is_dir()]
    package_deps = _package_json_deps(project_root / "package.json")
    python_deps = _python_deps(project_root)
    all_deps = package_deps | python_deps

    languages: list[str] = []
    frameworks: list[str] = []
    package_managers: list[str] = []
    test_tools: list[str] = []
    build_tools: list[str] = []
    doc_tools: list[str] = []
    ml_tools: list[str] = []
    frontend_tools: list[str] = []
    backend_tools: list[str] = []
    ci_tools: list[str] = []

    if (project_root / "package.json").exists():
        languages.append("javascript")
        package_managers.append("npm")
    if _has_source_file(project_root, (".ts", ".tsx")) or "typescript" in all_deps:
        languages.extend(["typescript", "javascript"])
    if {"pyproject.toml", "requirements.txt"} & {Path(item.path).name for item in scan.project_files}:
        languages.append("python")
        package_managers.append("pip")
    if (project_root / "uv.lock").exists():
        package_managers.append("uv")

    for dep in ("react", "vue", "next", "vite", "svelte"):
        if dep in all_deps or (dep == "vite" and (project_root / "vite.config.ts").exists()):
            frameworks.append(dep)
            frontend_tools.append(dep)
    for dep in ("fastapi", "django", "flask", "express", "nestjs"):
        if dep in all_deps or ("@nestjs/core" in all_deps and dep == "nestjs"):
            frameworks.append(dep)
            backend_tools.append(dep)
    if "@playwright/test" in all_deps or "playwright" in all_deps or (project_root / "playwright.config.ts").exists():
        test_tools.append("playwright")
    for dep in ("pytest", "unittest", "jest", "vitest", "selenium"):
        if dep in all_deps:
            test_tools.append(dep)
    if (project_root / "tests").exists() and "pytest" in all_deps:
        test_tools.append("pytest")

    for dep in ("vite", "webpack", "rollup", "gradle", "maven"):
        if dep in all_deps or any(dep in item for item in important_files):
            build_tools.append(dep)
    if ".github/workflows" in directory_signals:
        ci_tools.append("github-actions")
    if (project_root / "Dockerfile").exists():
        ci_tools.append("docker")
        build_tools.append("docker")

    if (project_root / "notebooks").exists() or "jupyter" in all_deps:
        doc_tools.append("jupyter")
    for dep in ("pandas", "torch", "tensorflow", "sklearn", "numpy"):
        if dep in all_deps:
            ml_tools.append(dep)
    if "scikit-learn" in all_deps:
        ml_tools.append("sklearn")

    task_keywords = set()
    task_keywords.update(_task_words(task))
    task_keywords.update(languages)
    task_keywords.update(frameworks)
    task_keywords.update(test_tools)
    task_keywords.update(ml_tools)
    if detection.primary_type == "web-frontend":
        task_keywords.add("frontend")
    if detection.primary_type == "python-package":
        task_keywords.update({"python", "package"})
    if detection.primary_type == "machine-learning" or ml_tools:
        task_keywords.update({"machine-learning", "notebook"})

    project_type = detection.primary_type
    if ml_tools and project_type in {"python-package", "python-data"}:
        project_type = "machine-learning"

    return ProjectProfile(
        project_type=project_type,
        languages=_dedupe(languages),
        frameworks=_dedupe(frameworks),
        package_managers=_dedupe(package_managers),
        test_tools=_dedupe(test_tools),
        build_tools=_dedupe(build_tools),
        doc_tools=_dedupe(doc_tools),
        ml_tools=_dedupe(ml_tools),
        frontend_tools=_dedupe(frontend_tools),
        backend_tools=_dedupe(backend_tools),
        ci_tools=_dedupe(ci_tools),
        important_files=sorted(important_files),
        directory_signals=sorted(directory_signals),
        dependency_keywords=_dedupe(all_deps),
        task_keywords=_dedupe(task_keywords),
    )
