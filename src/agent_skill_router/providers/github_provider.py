from __future__ import annotations

import base64
import math
import re
import urllib.parse
from datetime import datetime, timezone
from typing import Any

import yaml

from ..models import NetworkStatus, OnlineDiscoveryResult, OnlineSkillCandidate, ProjectProfile
from ..online import HttpClient

SKILL_README_TERMS = ("skill.md", "agent skills", "codex skills", "claude skills", "copilot skills", "cursor rules", "mcp")
GITHUB_API = "https://api.github.com"
MAX_SKILL_MD_BYTES = 256 * 1024


def is_skill_md_path(value: str) -> bool:
    path = value.replace("\\", "/").strip("/")
    if not path or ".." in path.split("/") or not path.endswith("/SKILL.md"):
        return path == "SKILL.md"
    return bool(
        re.fullmatch(r"(?:skills(?:/[^/]+)+|\.agents/skills/[^/]+|\.codex/skills/[^/]+)/SKILL\.md", path)
    )


def build_github_queries(profile: ProjectProfile) -> list[str]:
    signals = profile.task_keywords[:5] + profile.languages[:3] + profile.frameworks[:3] + profile.test_tools[:3]
    base = " ".join(dict.fromkeys(signals)).strip()
    queries = []
    if base:
        queries.extend(
            [
                f"{base} agent skill SKILL.md",
                f"{base} codex skill",
                f"{base} agent skill",
            ]
        )
    if profile.project_type:
        queries.append(f"{profile.project_type} codex skill SKILL.md")
    queries.extend(
        [
            "codex skills",
            "agent skills SKILL.md",
            "claude skills",
            "mcp server agent skill",
        ]
    )
    return list(dict.fromkeys(queries))[:8]


class GitHubProvider:
    name = "github"

    def __init__(self, client: HttpClient | Any | None = None):
        self.client = client or HttpClient()

    def search(self, profile: ProjectProfile, limit: int = 5) -> OnlineDiscoveryResult:
        repositories: dict[str, tuple[dict[str, Any], str]] = {}
        errors: list[str] = []
        rate_limit: int | None = None
        for query in build_github_queries(profile):
            encoded = urllib.parse.quote_plus(f"{query} in:name,description,readme")
            url = f"{GITHUB_API}/search/repositories?q={encoded}&per_page=10"
            try:
                payload, headers = self.client.get_json(url)
                if headers.get("x-ratelimit-remaining") is not None:
                    rate_limit = int(headers["x-ratelimit-remaining"])
            except Exception as exc:  # network boundary
                errors.append(str(exc))
                continue
            for repo in payload.get("items", []):
                key = str(repo.get("html_url") or repo.get("full_name") or "")
                if key and key not in repositories:
                    repositories[key] = (repo, query)

        preliminary = [
            self.build_candidate(profile, repo, query, "unknown", [], False)
            for repo, query in repositories.values()
        ]
        preliminary.sort(key=lambda item: item.final_score, reverse=True)
        shortlist_names = {item.name for item in preliminary[: max(limit * 3, 10)]}
        candidates = [
            self._candidate_from_repo(profile, repo, query)
            for repo, query in repositories.values()
            if str(repo.get("full_name") or repo.get("name") or "") in shortlist_names
        ]
        sorted_candidates = sorted(candidates, key=lambda item: item.final_score, reverse=True)[:limit]
        error = "; ".join(errors) if errors and not sorted_candidates else None
        return OnlineDiscoveryResult(
            project_profile=profile,
            local_selected_skills=[],
            online_candidates=sorted_candidates,
            fallback_recommendations=[],
            network_status=NetworkStatus(True, self.name, rate_limit, False, error),
            used_cache=False,
            errors=errors if not sorted_candidates else [],
            task="",
        )

    def _candidate_from_repo(self, profile: ProjectProfile, repo: dict[str, Any], query: str) -> OnlineSkillCandidate:
        owner_repo = str(repo.get("full_name", ""))
        branch = str(repo.get("default_branch") or "main")
        skill_paths = self.find_skill_paths(owner_repo, branch)
        has_skill_md = "yes" if skill_paths else "unknown"
        readme_mentions = self._readme_mentions_skill(owner_repo)
        return self.build_candidate(profile, repo, query, has_skill_md, skill_paths, readme_mentions)

    def find_skill_paths(self, full_name: str, branch: str) -> list[str]:
        try:
            tree_payload, _ = self.client.get_json(
                f"{GITHUB_API}/repos/{full_name}/git/trees/{urllib.parse.quote(branch, safe='')}?recursive=1"
            )
            if isinstance(tree_payload, dict) and isinstance(tree_payload.get("tree"), list):
                paths = [
                    str(item.get("path"))
                    for item in tree_payload["tree"]
                    if item.get("type") == "blob"
                    and is_skill_md_path(str(item.get("path") or ""))
                ]
                return sorted(paths)
        except Exception:
            pass

        paths: list[str] = []
        try:
            payload, _ = self.client.get_json(
                f"{GITHUB_API}/repos/{full_name}/contents/SKILL.md?ref={urllib.parse.quote(branch)}"
            )
            if isinstance(payload, dict) and payload.get("type", "file") == "file":
                paths.append("SKILL.md")
        except Exception:
            pass
        try:
            payload, _ = self.client.get_json(f"{GITHUB_API}/repos/{full_name}/contents/skills?ref={urllib.parse.quote(branch)}")
            if isinstance(payload, list):
                for item in payload:
                    if item.get("type") == "dir":
                        skill_path = f"skills/{item.get('name')}/SKILL.md"
                        try:
                            skill_payload, _ = self.client.get_json(
                                f"{GITHUB_API}/repos/{full_name}/contents/{skill_path}?ref={urllib.parse.quote(branch)}"
                            )
                            if isinstance(skill_payload, dict) and skill_payload.get("type", "file") == "file":
                                paths.append(skill_path)
                        except Exception:
                            continue
        except Exception:
            pass
        return paths

    def read_skill_metadata(self, full_name: str, branch: str, skill_path: str) -> dict[str, Any]:
        if not is_skill_md_path(skill_path):
            return {}
        try:
            payload, _ = self.client.get_json(
                f"{GITHUB_API}/repos/{full_name}/contents/{urllib.parse.quote(skill_path)}?ref={urllib.parse.quote(branch)}"
            )
            content = payload.get("content", "") if isinstance(payload, dict) else ""
            if payload.get("encoding") == "base64":
                raw = base64.b64decode(content)
            else:
                raw = str(content).encode("utf-8")
            if not raw or len(raw) > MAX_SKILL_MD_BYTES:
                return {}
            text = raw.decode("utf-8", errors="replace")
            if not text.startswith("---"):
                return {}
            parts = text.split("---", 2)
            if len(parts) < 3:
                return {}
            metadata = yaml.safe_load(parts[1]) or {}
            return metadata if isinstance(metadata, dict) else {}
        except Exception:
            return {}

    def _readme_mentions_skill(self, full_name: str) -> bool:
        try:
            payload, _ = self.client.get_json(f"{GITHUB_API}/repos/{full_name}/readme")
            content = payload.get("content", "")
            if payload.get("encoding") == "base64":
                text = base64.b64decode(content).decode("utf-8", errors="replace").lower()
            else:
                text = str(content).lower()
            return any(term in text for term in SKILL_README_TERMS)
        except Exception:
            return False

    def readme_mentions_skill(self, full_name: str) -> bool:
        return self._readme_mentions_skill(full_name)

    def build_candidate(
        self,
        profile: ProjectProfile,
        repo: dict[str, Any],
        matched_query: str,
        has_skill_md: str,
        skill_md_paths: list[str],
        readme_mentions_skill: bool,
        candidate_name: str | None = None,
        candidate_description: str | None = None,
        relevance_text: str | None = None,
    ) -> OnlineSkillCandidate:
        repository_name = str(repo.get("full_name") or repo.get("name") or "")
        name = candidate_name or repository_name
        description = candidate_description if candidate_description is not None else str(repo.get("description") or "")
        topics = [str(topic).lower() for topic in repo.get("topics", [])]
        searchable = (relevance_text or " ".join([name, description, " ".join(topics)])).lower()
        searchable_tokens = set(re.findall(r"[a-z0-9]+", searchable))
        signals: list[str] = []

        def match_any(values: list[str], label: str) -> bool:
            matched = False
            for value in values:
                value_tokens = set(re.findall(r"[a-z0-9]+", value.lower()))
                if value_tokens and value_tokens <= searchable_tokens:
                    signals.append(f"matched {label}: {value}")
                    matched = True
            return matched

        language_match = match_any(profile.languages, "language")
        framework_match = match_any(profile.frameworks, "framework")
        tool_match = match_any(profile.test_tools + profile.build_tools + profile.ml_tools + profile.frontend_tools + profile.backend_tools, "tool")
        task_match = match_any(profile.task_keywords, "task keyword")
        project_type_tokens = set(re.findall(r"[a-z0-9]+", profile.project_type.lower()))
        project_type_match = bool(
            profile.project_type != "unknown"
            and project_type_tokens
            and project_type_tokens <= searchable_tokens
        )
        if project_type_match:
            signals.append(f"matched project type: {profile.project_type}")
        if has_skill_md == "yes":
            signals.append("repository contains SKILL.md")
        elif readme_mentions_skill:
            signals.append("README mentions skill-like structure")

        project_relevance = (
            language_match * 0.10
            + framework_match * 0.20
            + tool_match * 0.20
            + task_match * 0.30
            + project_type_match * 0.20
        )
        skill_validity = 0.9 if has_skill_md == "yes" else 0.65 if readme_mentions_skill else 0.35
        stars = int(repo.get("stargazers_count") or 0)
        license_value = repo.get("license") or {}
        license_name = license_value.get("spdx_id") if isinstance(license_value, dict) else None
        quality = min(1.0, math.log10(stars + 1) / 4.0)
        if license_name:
            quality = min(1.0, quality + 0.15)
        freshness = _freshness_score(str(repo.get("updated_at") or ""))
        trust = 0.95 if repository_name.lower().startswith("openai/") else 0.75 if stars >= 500 else 0.55
        safety = 0.75
        if "curl | sh" in searchable or "token" in searchable:
            safety = 0.45
            signals.append("possible install or credential risk in metadata")
        final = (
            project_relevance * 0.50
            + skill_validity * 0.20
            + quality * 0.10
            + freshness * 0.08
            + trust * 0.07
            + safety * 0.05
        )
        return OnlineSkillCandidate(
            name=name,
            source=name,
            source_type="github_repo",
            url=str(repo.get("html_url") or ""),
            description=description,
            stars=stars,
            updated_at=str(repo.get("updated_at") or ""),
            license=license_name,
            topics=topics,
            default_branch=str(repo.get("default_branch") or "main"),
            matched_query=matched_query,
            has_skill_md=has_skill_md,
            skill_md_paths=skill_md_paths,
            readme_mentions_skill=readme_mentions_skill,
            project_type_match=project_type_match,
            task_match=task_match,
            framework_match=framework_match,
            language_match=language_match,
            tool_match=tool_match,
            matched_project_signals=signals,
            matched_reason="; ".join(signals[:4]) if signals else "Weak metadata match; inspect manually.",
            quality_score=round(quality, 3),
            project_relevance_score=round(project_relevance, 3),
            skill_validity_score=round(skill_validity, 3),
            freshness_score=round(freshness, 3),
            trust_score=round(trust, 3),
            safety_score=round(safety, 3),
            final_score=round(final, 3),
            install_target=".agents/skills/",
            install_preview="Open the repository, inspect SKILL.md and scripts, then copy the selected skill folder manually.",
            safety_note="Inspect SKILL.md and scripts before installing. Do not run remote install scripts automatically.",
        )


def _freshness_score(updated_at: str) -> float:
    try:
        updated = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
    except ValueError:
        return 0.4
    days = (datetime.now(timezone.utc) - updated).days
    if days <= 90:
        return 1.0
    if days <= 365:
        return 0.65
    return 0.3
