import json
from pathlib import Path

import pytest

from agent_skill_router.cli import main
from agent_skill_router.detector import detect_project
from agent_skill_router.discovery import discover_capabilities
from agent_skill_router.online import DiscoveryCache
from agent_skill_router.project_profile import build_project_profile
from agent_skill_router.providers.github_provider import GitHubProvider, build_github_queries
from agent_skill_router.scanner import scan_capabilities


@pytest.fixture(autouse=True)
def isolate_user_skill_directories(tmp_path, monkeypatch):
    home = tmp_path / "isolated-home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("CODEX_HOME", str(home / ".codex"))


class FakeClient:
    def __init__(self, payloads=None, error=None):
        self.payloads = payloads or {}
        self.error = error
        self.urls = []

    def get_json(self, url, headers=None):
        self.urls.append(url)
        if self.error:
            raise self.error
        for key, payload in self.payloads.items():
            if key in url:
                return payload, {"x-ratelimit-remaining": "42"}
        return {"items": []}, {"x-ratelimit-remaining": "42"}


def _python_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\ndependencies=['pytest']\n", encoding="utf-8")
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    profile = build_project_profile(tmp_path, scan, detection, task="software testing")
    return scan, detection, profile


def test_online_query_generation_uses_project_profile_keywords(tmp_path):
    _, _, profile = _python_project(tmp_path)

    queries = build_github_queries(profile)

    joined = " ".join(queries)
    assert "python" in joined
    assert "pytest" in joined
    assert "SKILL.md" in joined


def test_github_provider_parses_candidate_and_skill_metadata(tmp_path):
    _, _, profile = _python_project(tmp_path)
    client = FakeClient(
        {
            "search/repositories": {
                "items": [
                    {
                        "full_name": "acme/pytest-skill",
                        "html_url": "https://github.com/acme/pytest-skill",
                        "description": "pytest Codex skill",
                        "stargazers_count": 5,
                        "updated_at": "2026-05-01T00:00:00Z",
                        "license": {"spdx_id": "MIT"},
                        "topics": ["pytest", "codex-skills"],
                        "default_branch": "main",
                    }
                ]
            },
            "contents/SKILL.md": {"name": "SKILL.md"},
            "contents/skills": [],
            "readme": {"content": "Q29kZXggU2tpbGxzIGFuZCBTS0lMTC5tZA==", "encoding": "base64"},
        }
    )

    result = GitHubProvider(client=client).search(profile, limit=1)

    assert result.candidates[0].name == "acme/pytest-skill"
    assert result.candidates[0].has_skill_md == "yes"
    assert result.candidates[0].readme_mentions_skill is True
    assert result.network_status.rate_limit_remaining == 42
    assert all("sort=stars" not in url for url in client.urls)


def test_skill_validity_score_is_higher_when_skill_md_exists(tmp_path):
    _, _, profile = _python_project(tmp_path)
    provider = GitHubProvider(client=FakeClient())
    with_skill = provider.build_candidate(
        profile,
        {
            "full_name": "acme/pytest-skill",
            "html_url": "https://github.com/acme/pytest-skill",
            "description": "pytest skill",
            "stargazers_count": 1,
            "updated_at": "2026-05-01T00:00:00Z",
            "license": {"spdx_id": "MIT"},
            "topics": ["pytest"],
            "default_branch": "main",
        },
        "python pytest skill SKILL.md",
        has_skill_md="yes",
        skill_md_paths=["SKILL.md"],
        readme_mentions_skill=True,
    )
    unknown = provider.build_candidate(
        profile,
        {
            "full_name": "acme/pytest-helper",
            "html_url": "https://github.com/acme/pytest-helper",
            "description": "pytest helper",
            "stargazers_count": 1000,
            "updated_at": "2026-05-01T00:00:00Z",
            "license": {"spdx_id": "MIT"},
            "topics": ["pytest"],
            "default_branch": "main",
        },
        "python pytest skill SKILL.md",
        has_skill_md="unknown",
        skill_md_paths=[],
        readme_mentions_skill=False,
    )

    assert with_skill.skill_validity_score > unknown.skill_validity_score


def test_project_relevance_outweighs_stars(tmp_path):
    _, _, profile = _python_project(tmp_path)
    provider = GitHubProvider(client=FakeClient())
    relevant = provider.build_candidate(
        profile,
        {"full_name": "small/pytest-skill", "html_url": "https://github.com/small/pytest-skill", "description": "pytest testing skill", "stargazers_count": 5, "updated_at": "2026-05-01T00:00:00Z", "license": {"spdx_id": "MIT"}, "topics": ["pytest"], "default_branch": "main"},
        "python pytest skill",
        has_skill_md="yes",
        skill_md_paths=["SKILL.md"],
        readme_mentions_skill=True,
    )
    popular = provider.build_candidate(
        profile,
        {"full_name": "popular/frontend-skill", "html_url": "https://github.com/popular/frontend-skill", "description": "react frontend skill", "stargazers_count": 1000, "updated_at": "2026-05-01T00:00:00Z", "license": {"spdx_id": "MIT"}, "topics": ["react"], "default_branch": "main"},
        "python pytest skill",
        has_skill_md="yes",
        skill_md_paths=["SKILL.md"],
        readme_mentions_skill=True,
    )

    assert relevant.final_score > popular.final_score


def test_short_language_name_does_not_match_repository_substring():
    from agent_skill_router.models import ProjectProfile

    profile = ProjectProfile(
        project_type="unknown",
        languages=["go"],
        frameworks=[],
        package_managers=[],
        test_tools=[],
        build_tools=[],
        doc_tools=[],
        ml_tools=[],
        frontend_tools=[],
        backend_tools=[],
        ci_tools=[],
        important_files=[],
        directory_signals=[],
        dependency_keywords=[],
        task_keywords=[],
    )
    candidate = GitHubProvider(client=FakeClient()).build_candidate(
        profile,
        {
            "full_name": "acme/django-helper",
            "html_url": "https://github.com/acme/django-helper",
            "description": "Django helper",
            "stargazers_count": 0,
            "updated_at": "2026-05-01T00:00:00Z",
            "license": None,
            "topics": [],
            "default_branch": "main",
        },
        "go agent skill",
        has_skill_md="unknown",
        skill_md_paths=[],
        readme_mentions_skill=False,
    )

    assert candidate.language_match is False
    assert candidate.project_relevance_score == 0.0


def test_project_relevance_uses_all_five_weighted_dimensions(tmp_path):
    _, _, profile = _python_project(tmp_path)
    candidate = GitHubProvider(client=FakeClient()).build_candidate(
        profile,
        {
            "full_name": "acme/python-pytest-helper",
            "html_url": "https://github.com/acme/python-pytest-helper",
            "description": "Python pytest software testing helper",
            "stargazers_count": 0,
            "updated_at": "2026-05-01T00:00:00Z",
            "license": None,
            "topics": [],
            "default_branch": "main",
        },
        "python pytest agent skill",
        has_skill_md="unknown",
        skill_md_paths=[],
        readme_mentions_skill=False,
    )

    assert candidate.project_type_match is False
    assert candidate.project_relevance_score < 1.0


def test_discover_online_returns_candidates_when_no_local_skill(tmp_path):
    scan, detection, profile = _python_project(tmp_path)
    provider = GitHubProvider(
        client=FakeClient(
            {
                "search/repositories": {
                    "items": [
                        {"full_name": "acme/pytest-skill", "html_url": "https://github.com/acme/pytest-skill", "description": "pytest skill", "stargazers_count": 5, "updated_at": "2026-05-01T00:00:00Z", "license": {"spdx_id": "MIT"}, "topics": ["pytest"], "default_branch": "main"}
                    ]
                },
                "contents/SKILL.md": {"name": "SKILL.md"},
                "contents/skills": [],
                "readme": {"content": "U0tJTEwubWQ=", "encoding": "base64"},
            }
        )
    )

    result = discover_capabilities(tmp_path, "software testing", online=True, provider=provider, cache=DiscoveryCache.disabled())

    assert result.project_profile.project_type == profile.project_type
    assert result.online_candidates
    assert result.network_status.online_enabled is True


def test_discover_online_failure_falls_back_to_offline_recommendations(tmp_path):
    provider = GitHubProvider(client=FakeClient(error=RuntimeError("network down")))

    result = discover_capabilities(tmp_path, "software testing", online=True, provider=provider, cache=DiscoveryCache.disabled())

    assert result.online_candidates == []
    assert result.fallback_recommendations
    assert result.network_status.error


def test_discover_online_json_is_parseable(tmp_path, monkeypatch, capsys):
    provider = GitHubProvider(client=FakeClient({"search/repositories": {"items": []}}))
    monkeypatch.setattr("agent_skill_router.discovery.default_provider", lambda: provider)

    exit_code = main(["--root", str(tmp_path), "discover", "--task", "software testing", "--online", "--json", "--no-cache"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert "project_profile" in payload
    assert payload["network_status"]["online_enabled"] is True


def test_activate_online_generates_online_activation_plan(tmp_path, monkeypatch, capsys):
    provider = GitHubProvider(
        client=FakeClient(
            {
                "search/repositories": {
                    "items": [
                        {"full_name": "acme/pytest-skill", "html_url": "https://github.com/acme/pytest-skill", "description": "pytest skill", "stargazers_count": 5, "updated_at": "2026-05-01T00:00:00Z", "license": {"spdx_id": "MIT"}, "topics": ["pytest"], "default_branch": "main"}
                    ]
                },
                "contents/SKILL.md": {"name": "SKILL.md"},
                "contents/skills": [],
                "readme": {"content": "U0tJTEwubWQ=", "encoding": "base64"},
            }
        )
    )
    monkeypatch.setattr("agent_skill_router.discovery.default_provider", lambda: provider)

    exit_code = main(["--root", str(tmp_path), "activate", "--task", "software testing", "--online"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Online Skill Discovery Activation Plan" in output
    assert "Safe installation workflow" in output
    assert "install-skill --url https://github.com/acme/pytest-skill --skill-path SKILL.md --target user" in output
    assert "install-skill --url https://github.com/acme/pytest-skill --skill-path SKILL.md --dry-run" in output
    assert "discovery.json" not in output
    assert "Decline installation" in output
    assert "continue the original task directly with Codex's built-in capabilities" in output
    assert "https://github.com/acme/pytest-skill" in output


def test_activate_online_without_candidates_does_not_offer_candidate_one(tmp_path, monkeypatch, capsys):
    provider = GitHubProvider(client=FakeClient({"search/repositories": {"items": []}}))
    monkeypatch.setattr("agent_skill_router.discovery.default_provider", lambda: provider)

    exit_code = main(["--root", str(tmp_path), "activate", "--task", "unknown task", "--online", "--no-cache"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "No online candidates were found" in output
    assert "Install candidate 1" not in output
    assert "install-skill" not in output
    assert "continue the original task directly" in output


def test_cache_read_write_and_no_cache_bypass(tmp_path):
    cache_file = tmp_path / "cache.json"
    cache = DiscoveryCache(cache_file, ttl_seconds=3600)
    key = "demo"
    payload = {"items": [1]}

    cache.write(key, payload)

    assert cache.read(key) == payload
    assert DiscoveryCache(cache_file, ttl_seconds=3600, enabled=False).read(key) is None
