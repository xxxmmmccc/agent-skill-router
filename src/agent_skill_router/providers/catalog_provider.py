from __future__ import annotations

from dataclasses import replace

from ..models import NetworkStatus, OnlineDiscoveryResult, OnlineSkillCandidate, ProjectProfile
from .github_provider import GITHUB_API, GitHubProvider

CATALOG_SOURCES = [
    {
        "name": "openai-skills",
        "url": "https://github.com/openai/skills",
        "full_name": "openai/skills",
        "type": "github_repo",
        "trust_level": "official",
        "priority": "high",
    }
]
CATALOG_TOPICS = ["codex-skills", "agent-skills", "claude-skills", "mcp-server"]


class CatalogProvider:
    name = "catalog"

    def __init__(self, github: GitHubProvider | None = None):
        self.github = github or GitHubProvider()

    def search(self, profile: ProjectProfile, limit: int = 5) -> OnlineDiscoveryResult:
        candidates: list[OnlineSkillCandidate] = []
        errors: list[str] = []
        rate_limit: int | None = None
        for source in CATALOG_SOURCES:
            full_name = str(source["full_name"])
            try:
                repo, headers = self.github.client.get_json(f"{GITHUB_API}/repos/{full_name}")
                if headers.get("x-ratelimit-remaining") is not None:
                    rate_limit = int(headers["x-ratelimit-remaining"])
                branch = str(repo.get("default_branch") or "main")
                paths = self.github.find_skill_paths(full_name, branch)
                readme_mentions = self.github.readme_mentions_skill(full_name)
                concrete: list[OnlineSkillCandidate] = []
                for path in paths:
                    metadata = self.github.read_skill_metadata(full_name, branch, path)
                    if not metadata:
                        continue
                    skill_name = str(metadata.get("name") or path.split("/")[-2])
                    description = str(metadata.get("description") or "")
                    candidate = self.github.build_candidate(
                        profile,
                        repo,
                        f"official catalog {source['name']}",
                        "yes",
                        [path],
                        True,
                        candidate_name=skill_name,
                        candidate_description=description,
                        relevance_text=f"{skill_name} {description} {path}",
                    )
                    signals = ["official catalog source", *candidate.matched_project_signals]
                    concrete.append(
                        replace(
                            candidate,
                            source=str(source["name"]),
                            source_type="official_catalog",
                            matched_project_signals=signals,
                            matched_reason="; ".join(signals[:4]),
                        )
                    )
                if concrete:
                    candidates.extend(concrete)
                else:
                    candidate = self.github.build_candidate(
                        profile,
                        repo,
                        f"official catalog {source['name']}",
                        "yes" if paths else "unknown",
                        paths,
                        readme_mentions,
                    )
                    signals = ["official catalog source", *candidate.matched_project_signals]
                    candidates.append(
                        replace(
                            candidate,
                            source=str(source["name"]),
                            source_type="official_catalog",
                            matched_project_signals=signals,
                            matched_reason="; ".join(signals[:4]),
                        )
                    )
            except Exception as exc:
                errors.append(f"{source['name']}: {exc}")
        candidates.sort(key=lambda item: item.final_score, reverse=True)
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=[],
            online_candidates=candidates[:limit],
            fallback_recommendations=[],
            network_status=NetworkStatus(
                True,
                self.name,
                rate_limit,
                False,
                "; ".join(errors) if errors and not candidates else None,
            ),
            used_cache=False,
            errors=errors if not candidates else [],
            task="",
        )


class CombinedProvider:
    name = "github+catalog"

    def __init__(
        self,
        github: GitHubProvider | None = None,
        catalog: CatalogProvider | None = None,
    ):
        self.github = github or GitHubProvider()
        self.catalog = catalog or CatalogProvider(self.github)

    def search(self, profile: ProjectProfile, limit: int = 5) -> OnlineDiscoveryResult:
        results = [self.github.search(profile, limit=max(limit, 5)), self.catalog.search(profile, limit=limit)]
        candidates: dict[str, OnlineSkillCandidate] = {}
        errors: list[str] = []
        remaining: list[int] = []
        for result in results:
            errors.extend(result.errors)
            if result.network_status.rate_limit_remaining is not None:
                remaining.append(result.network_status.rate_limit_remaining)
            for candidate in result.online_candidates:
                existing = candidates.get(candidate.url)
                if (
                    existing is None
                    or candidate.final_score > existing.final_score
                    or (
                        candidate.final_score == existing.final_score
                        and candidate.source_type == "official_catalog"
                    )
                ):
                    candidates[candidate.url] = candidate
        ranked = sorted(candidates.values(), key=lambda item: item.final_score, reverse=True)[:limit]
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=[],
            online_candidates=ranked,
            fallback_recommendations=[],
            network_status=NetworkStatus(
                True,
                self.name,
                min(remaining) if remaining else None,
                False,
                "; ".join(errors) if errors and not ranked else None,
            ),
            used_cache=False,
            errors=errors if not ranked else [],
            task="",
        )
