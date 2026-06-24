from __future__ import annotations

import json
from pathlib import Path

from .detector import detect_project
from .models import NetworkStatus, OnlineDiscoveryResult
from .online import DiscoveryCache, cache_key
from .project_profile import build_project_profile
from .providers.catalog_provider import CombinedProvider
from .providers.github_provider import GitHubProvider
from .recommender import recommend_capabilities
from .scanner import scan_capabilities
from .selector import select_capabilities

LOCAL_CONFIDENCE_THRESHOLD = 0.65


def default_provider() -> CombinedProvider:
    return CombinedProvider()


def discover_capabilities(
    root: str | Path = ".",
    task: str | None = None,
    online: bool = False,
    no_cache: bool = False,
    provider: GitHubProvider | None = None,
    cache: DiscoveryCache | None = None,
) -> OnlineDiscoveryResult:
    project_root = Path(root).resolve()
    scan = scan_capabilities(project_root)
    detection = detect_project(project_root, scan)
    profile = build_project_profile(project_root, scan, detection, task=task)
    selection = select_capabilities(detection, scan, task=task)
    high_confidence = [skill for skill in selection.selected_skills if skill.score >= LOCAL_CONFIDENCE_THRESHOLD]
    fallback = recommend_capabilities(detection, scan, task=task, limit=5)

    if not online:
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=high_confidence,
            online_candidates=[],
            fallback_recommendations=[] if high_confidence else fallback,
            network_status=NetworkStatus(False, "offline", None, False, None),
            used_cache=False,
            errors=[],
            task=task or "",
        )
    if high_confidence:
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=high_confidence,
            online_candidates=[],
            fallback_recommendations=[],
            network_status=NetworkStatus(True, "local", None, False, None),
            used_cache=False,
            errors=[],
            task=task or "",
        )

    active_cache = cache if cache is not None else DiscoveryCache(enabled=not no_cache)
    if no_cache:
        active_cache = DiscoveryCache.disabled()
    key = cache_key(profile)
    cached = active_cache.read(key)
    if cached:
        return _result_from_dict(cached, used_cache=True)

    provider = provider or default_provider()
    try:
        result = provider.search(profile, limit=5)
    except Exception as exc:
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=[],
            online_candidates=[],
            fallback_recommendations=fallback,
            network_status=NetworkStatus(True, getattr(provider, "name", "unknown"), None, False, str(exc)),
            used_cache=False,
            errors=[str(exc)],
            task=task or "",
        )

    candidates = result.online_candidates
    errors = result.errors
    fallback_result = [] if candidates else fallback
    network = NetworkStatus(
        True,
        result.network_status.provider,
        result.network_status.rate_limit_remaining,
        False,
        result.network_status.error,
    )
    final = OnlineDiscoveryResult(profile, [], candidates, fallback_result, network, False, errors, task or "")
    if candidates:
        active_cache.write(key, final.to_dict())
    return final


def _result_from_dict(data: dict, used_cache: bool) -> OnlineDiscoveryResult:
    from .models import OnlineSkillCandidate, ProjectProfile, Recommendation, SelectedCapability

    profile = ProjectProfile(**data["project_profile"])
    selected = [SelectedCapability(**item) for item in data.get("local_selected_skills", [])]
    candidates = [OnlineSkillCandidate(**item) for item in data.get("online_candidates", [])]
    fallback = [Recommendation(**item) for item in data.get("fallback_recommendations", [])]
    network_data = data.get("network_status", {})
    network = NetworkStatus(
        bool(network_data.get("online_enabled", True)),
        str(network_data.get("provider", "cache")),
        network_data.get("rate_limit_remaining"),
        True,
        network_data.get("error"),
    )
    return OnlineDiscoveryResult(profile, selected, candidates, fallback, network, used_cache, data.get("errors", []), data.get("task", ""))


def dumps_discovery(result: OnlineDiscoveryResult) -> str:
    return json.dumps(result.to_dict(), ensure_ascii=False, indent=2, sort_keys=True)
