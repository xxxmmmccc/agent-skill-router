from __future__ import annotations

from pathlib import Path

from .matching import CATEGORY_TOKENS, canonical_tokens, task_tokens
from .models import DetectionResult, ScanResult, SelectedCapability, SelectionResult
from .recommender import recommend_capabilities
from .risk import assess_risk

DOMAIN_KEYWORDS = CATEGORY_TOKENS


def _tokens(text: str) -> set[str]:
    return task_tokens(text)


def _skill_text(skill) -> str:
    description = str(skill.metadata.get("description") or "")
    path_parts = " ".join(Path(skill.path).parts[-4:])
    return f"{skill.name} {description} {path_parts}"


def _score_skill(skill, project_type: str, task: str) -> tuple[float, list[str], str]:
    description = str(skill.metadata.get("description") or "")
    task_context_tokens = _tokens(task)
    task_direct_tokens = canonical_tokens(task)
    if not task_direct_tokens and task_context_tokens:
        task_direct_tokens = task_context_tokens
    description_tokens = canonical_tokens(description)
    name_tokens = canonical_tokens(f"{skill.name} {Path(skill.path).parent.name}")
    project_tokens = DOMAIN_KEYWORDS.get(project_type, set())

    description_hits = sorted(task_direct_tokens & description_tokens)
    inferred_hits = sorted((task_context_tokens - task_direct_tokens) & description_tokens)
    name_hits = sorted(task_direct_tokens & name_tokens)
    project_hits = sorted(project_tokens & (description_tokens | name_tokens))

    raw = 0.0
    raw += min(0.55, len(description_hits) * 0.18)
    raw += min(0.10, len(inferred_hits) * 0.04)
    raw += min(0.25, len(project_hits) * 0.08)
    raw += min(0.25, len(name_hits) * 0.20)

    # Helpful domain inference when users use broad words like "report" or "slides".
    task_domain_hits = sorted(task_direct_tokens & set().union(*DOMAIN_KEYWORDS.values()))
    skill_domain_hits = sorted(set(canonical_tokens(_skill_text(skill))) & set().union(*DOMAIN_KEYWORDS.values()))
    overlap = sorted(set(task_domain_hits) & set(skill_domain_hits))
    raw += min(0.15, len(overlap) * 0.05)

    matched = sorted(set(description_hits + inferred_hits + name_hits + project_hits + overlap))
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
        if skill.location_type == "project" and score > 0:
            score = min(1.0, score + 0.12)
            why = f"{why} Project-local skill received a location preference."
        risk = assess_risk(Path(skill.path).parent)
        if risk.level == "high":
            score *= 0.85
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

    minimum_score = 0.30 if _tokens(task_text) else 0.15
    selected = [item for item in selected if item.score >= minimum_score]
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
