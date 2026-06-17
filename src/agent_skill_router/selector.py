from __future__ import annotations

import re
from pathlib import Path

from .models import DetectionResult, ScanResult, SelectedCapability, SelectionResult
from .recommender import recommend_capabilities
from .risk import assess_risk

DOMAIN_KEYWORDS = {
    "software-testing": {"test", "testing", "pytest", "qa", "coverage", "quality"},
    "slides-presentation": {"slide", "slides", "ppt", "pptx", "presentation", "deck"},
    "documentation": {"doc", "docs", "documentation", "readme", "manual"},
    "academic-report": {"report", "paper", "thesis", "citation", "academic"},
    "web-frontend": {"frontend", "ui", "react", "vue", "browser"},
    "python-package": {"python", "package", "cli", "pytest"},
    "python-data": {"data", "pandas", "notebook", "analysis"},
    "machine-learning": {"ml", "model", "training", "evaluation"},
    "devops": {"docker", "ci", "deploy", "workflow"},
}
STOPWORDS = {"a", "an", "and", "for", "the", "to", "with", "create", "write", "make", "current"}


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in STOPWORDS and len(token) > 1}


def _skill_text(skill) -> str:
    description = str(skill.metadata.get("description") or "")
    path_parts = " ".join(Path(skill.path).parts[-4:])
    return f"{skill.name} {description} {path_parts}"


def _score_skill(skill, project_type: str, task: str) -> tuple[float, list[str], str]:
    description = str(skill.metadata.get("description") or "")
    task_tokens = _tokens(task)
    description_tokens = _tokens(description)
    name_tokens = _tokens(f"{skill.name} {Path(skill.path).parent.name}")
    project_tokens = DOMAIN_KEYWORDS.get(project_type, set())

    description_hits = sorted(task_tokens & description_tokens)
    name_hits = sorted(task_tokens & name_tokens)
    project_hits = sorted(project_tokens & (description_tokens | name_tokens))

    raw = 0.0
    raw += min(0.55, len(description_hits) * 0.14)
    raw += min(0.25, len(project_hits) * 0.08)
    raw += min(0.20, len(name_hits) * 0.10)

    # Helpful domain inference when users use broad words like "report" or "slides".
    task_domain_hits = sorted(task_tokens & set().union(*DOMAIN_KEYWORDS.values()))
    skill_domain_hits = sorted(set(_tokens(_skill_text(skill))) & set().union(*DOMAIN_KEYWORDS.values()))
    overlap = sorted(set(task_domain_hits) & set(skill_domain_hits))
    raw += min(0.15, len(overlap) * 0.05)

    matched = sorted(set(description_hits + name_hits + project_hits + overlap))
    why = "Matched task and project context." if matched else "Low-confidence local skill match."
    return min(1.0, raw), matched, why


def select_capabilities(
    detection: DetectionResult,
    scan: ScanResult,
    task: str | None = None,
    limit: int = 3,
) -> SelectionResult:
    task_text = task or ""
    selected: list[SelectedCapability] = []
    for skill in scan.skills:
        score, matched_terms, why = _score_skill(skill, detection.primary_type, task_text)
        risk = assess_risk(Path(skill.path).parent)
        if risk.level == "high":
            score *= 0.55
            why = f"{why} High risk findings lowered ranking."
        if score <= 0:
            continue
        selected.append(
            SelectedCapability(
                name=skill.name,
                kind=skill.kind,
                path=skill.path,
                description=str(skill.metadata.get("description") or ""),
                score=round(min(1.0, score), 3),
                why=why,
                matched_terms=matched_terms,
                risk_warning=risk.level,
                risk_recommendation=risk.recommendation,
            )
        )

    selected.sort(key=lambda item: item.score, reverse=True)
    selected = selected[:limit]
    fallback = [] if selected else recommend_capabilities(detection, scan, task=task_text, limit=5)
    return SelectionResult(
        root=scan.root,
        project_type=detection.primary_type,
        task=task_text,
        local_capability_count=len(scan.skills) + len(scan.instruction_files) + len(scan.mcp_configs),
        selected_skills=selected,
        fallback_recommendations=fallback,
        instruction_file_count=len(scan.instruction_files),
        mcp_config_count=len(scan.mcp_configs),
    )
