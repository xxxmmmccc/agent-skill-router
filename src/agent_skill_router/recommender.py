from __future__ import annotations

from importlib import resources
from typing import Any

import yaml

from .models import DetectionResult, Recommendation, ScanResult

TASK_KEYWORDS = {
    "software-testing": {"test", "testing", "pytest", "qa"},
    "documentation": {"doc", "docs", "readme", "documentation"},
    "academic-report": {"paper", "thesis", "academic", "report"},
    "slides-presentation": {"slides", "ppt", "presentation", "deck"},
    "devops": {"docker", "ci", "deploy", "workflow"},
    "machine-learning": {"ml", "model", "training"},
    "web-frontend": {"ui", "frontend", "react", "vue", "browser"},
    "python-data": {"data", "pandas", "analysis", "notebook"},
}


def load_catalog() -> dict[str, list[dict[str, Any]]]:
    catalog = resources.files("agent_skill_router").joinpath("data/recommendation_catalog.yaml")
    data = yaml.safe_load(catalog.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return {}
    return {str(key): list(value or []) for key, value in data.items()}


def _task_categories(task: str | None) -> list[str]:
    if not task:
        return []
    lowered = task.lower()
    scored: list[tuple[int, str]] = []
    for category, keywords in TASK_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in lowered)
        if score:
            scored.append((score, category))
    return [category for _, category in sorted(scored, reverse=True)]


def _installed_names(scan: ScanResult) -> set[str]:
    return {skill.name.lower() for skill in scan.skills}


def _is_installed(item_name: str, installed: set[str]) -> bool:
    normalized = item_name.lower()
    tokens = {part for part in normalized.replace("_", "-").split("-") if part not in {"skill", "agent"}}
    for existing in installed:
        if normalized == existing or normalized in existing or existing in normalized:
            return True
        if tokens and all(token in existing for token in tokens):
            return True
    return False


def _matched_reason(category: str, task_categories: list[str], detection: DetectionResult) -> str:
    if category in task_categories:
        return f"Matched requested task to {category}."
    if category == detection.primary_type:
        return f"Matched detected project type {detection.primary_type}."
    return "General agent capability recommended as a safe default."


def recommend_capabilities(
    detection: DetectionResult,
    scan: ScanResult,
    task: str | None = None,
    limit: int = 5,
) -> list[Recommendation]:
    catalog = load_catalog()
    task_categories = _task_categories(task)
    categories: list[str] = []
    categories.extend(task_categories)
    if detection.primary_type != "unknown":
        categories.append(detection.primary_type)
    categories.append("general-agent")

    installed = _installed_names(scan)
    seen: set[str] = set()
    recommendations: list[Recommendation] = []
    for category in categories:
        for raw in catalog.get(category, []):
            name = str(raw["name"])
            if name in seen:
                continue
            seen.add(name)
            already = _is_installed(name, installed)
            note = str(raw["safety_note"])
            if already:
                note = f"Already installed; no install needed. {note}"
            confidence = float(raw.get("confidence", 0.5))
            if already:
                confidence = min(1.0, confidence + 0.05)
            recommendations.append(
                Recommendation(
                    name=name,
                    category=str(raw.get("category", category)),
                    best_for=str(raw["best_for"]),
                    why=str(raw["why"]),
                    install_target=str(raw["install_target"]),
                    safety_note=note,
                    confidence=confidence,
                    already_installed=already,
                    matched_reason=_matched_reason(category, task_categories, detection),
                    missing_capability=(
                        "No missing capability; related skill is already installed."
                        if already
                        else f"Missing local capability for {raw['best_for']}."
                    ),
                    beginner_friendly=bool(raw.get("beginner_friendly", True)),
                )
            )
            if len(recommendations) >= limit:
                return recommendations
    return recommendations

