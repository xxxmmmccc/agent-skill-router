from __future__ import annotations

from ..models import NetworkStatus, OnlineDiscoveryResult, ProjectProfile

CATALOG_SOURCES = [
    {
        "name": "openai-skills",
        "url": "https://github.com/openai/skills",
        "type": "github_repo",
        "trust_level": "official",
        "priority": "high",
    }
]
CATALOG_TOPICS = ["codex-skills", "agent-skills", "claude-skills", "mcp-server"]


class CatalogProvider:
    name = "catalog"

    def search(self, profile: ProjectProfile, limit: int = 5) -> OnlineDiscoveryResult:
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=[],
            online_candidates=[],
            fallback_recommendations=[],
            network_status=NetworkStatus(True, self.name, None, False, None),
            used_cache=False,
            errors=[],
            task="",
        )
