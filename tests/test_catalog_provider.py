import base64

from agent_skill_router.discovery import default_provider
from agent_skill_router.models import ProjectProfile
from agent_skill_router.providers.catalog_provider import CatalogProvider, CombinedProvider
from agent_skill_router.providers.github_provider import GitHubProvider


def _profile():
    return ProjectProfile(
        project_type="python-package",
        languages=["python"],
        frameworks=[],
        package_managers=["pip"],
        test_tools=["pytest"],
        build_tools=[],
        doc_tools=[],
        ml_tools=[],
        frontend_tools=[],
        backend_tools=[],
        ci_tools=[],
        important_files=["pyproject.toml"],
        directory_signals=["tests"],
        dependency_keywords=["pytest"],
        task_keywords=["python", "pytest", "testing"],
    )


class OfficialCatalogClient:
    def get_json(self, url, headers=None):
        if url.endswith("/repos/openai/skills"):
            return {
                "full_name": "openai/skills",
                "html_url": "https://github.com/openai/skills",
                "description": "Official Codex skills including Python and pytest workflows",
                "stargazers_count": 100,
                "updated_at": "2026-06-01T00:00:00Z",
                "license": {"spdx_id": "MIT"},
                "topics": ["codex-skills", "python", "pytest"],
                "default_branch": "main",
            }, {"x-ratelimit-remaining": "50"}
        if "/git/trees/main?recursive=1" in url:
            return {
                "tree": [
                    {"path": "skills/python-testing/SKILL.md", "type": "blob"},
                    {"path": "skills/documentation/SKILL.md", "type": "blob"},
                    {"path": "examples/not-a-skill.md", "type": "blob"},
                ]
            }, {}
        if "/contents/skills/python-testing/SKILL.md" in url:
            content = b"---\nname: python-testing\ndescription: Test Python packages with pytest.\n---\n"
            return {"path": "skills/python-testing/SKILL.md", "type": "file", "content": base64.b64encode(content).decode(), "encoding": "base64"}, {}
        if "/contents/skills/documentation/SKILL.md" in url:
            content = b"---\nname: documentation\ndescription: Write project documentation and manuals.\n---\n"
            return {"path": "skills/documentation/SKILL.md", "type": "file", "content": base64.b64encode(content).decode(), "encoding": "base64"}, {}
        if url.endswith("/repos/openai/skills/readme"):
            return {
                "content": base64.b64encode(b"Official Codex Skills with SKILL.md files").decode(),
                "encoding": "base64",
            }, {}
        raise RuntimeError(url)


def test_catalog_provider_returns_verified_official_candidate():
    github = GitHubProvider(client=OfficialCatalogClient())

    result = CatalogProvider(github=github).search(_profile(), limit=3)

    assert result.online_candidates
    candidate = result.online_candidates[0]
    assert candidate.source == "openai-skills"
    assert candidate.source_type == "official_catalog"
    assert candidate.has_skill_md == "yes"
    assert candidate.name == "python-testing"
    assert candidate.skill_md_paths == ["skills/python-testing/SKILL.md"]
    assert candidate.trust_score == 0.95


def test_catalog_expands_each_skill_md_into_candidate():
    github = GitHubProvider(client=OfficialCatalogClient())

    result = CatalogProvider(github=github).search(_profile(), limit=5)

    assert [item.name for item in result.online_candidates] == ["python-testing", "documentation"]
    assert [item.skill_md_paths for item in result.online_candidates] == [
        ["skills/python-testing/SKILL.md"],
        ["skills/documentation/SKILL.md"],
    ]


def test_find_skill_paths_accepts_nested_and_codex_layouts():
    class NestedLayoutClient:
        def get_json(self, url, headers=None):
            return {
                "tree": [
                    {"path": ".agents/skills/demo/SKILL.md", "type": "blob"},
                    {"path": ".codex/skills/demo/SKILL.md", "type": "blob"},
                    {"path": "skills/testing/playwright/SKILL.md", "type": "blob"},
                    {"path": "unrelated/SKILL.md", "type": "blob"},
                ]
            }, {}

    provider = GitHubProvider(client=NestedLayoutClient())

    assert provider.find_skill_paths("acme/skills", "main") == [
        ".agents/skills/demo/SKILL.md",
        ".codex/skills/demo/SKILL.md",
        "skills/testing/playwright/SKILL.md",
    ]


def test_default_online_provider_combines_github_and_catalog():
    assert isinstance(default_provider(), CombinedProvider)
