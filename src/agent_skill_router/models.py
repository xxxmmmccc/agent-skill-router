from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Capability:
    name: str
    kind: str
    path: str
    location_type: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ProjectFile:
    kind: str
    path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScanResult:
    root: str
    skills: list[Capability]
    instruction_files: list[Capability]
    mcp_configs: list[Capability]
    project_files: list[ProjectFile]

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "skills": [item.to_dict() for item in self.skills],
            "instruction_files": [item.to_dict() for item in self.instruction_files],
            "mcp_configs": [item.to_dict() for item in self.mcp_configs],
            "project_files": [item.to_dict() for item in self.project_files],
        }


@dataclass(frozen=True)
class DetectionResult:
    primary_type: str
    scores: dict[str, float]
    evidence: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Recommendation:
    name: str
    category: str
    best_for: str
    why: str
    install_target: str
    safety_note: str
    confidence: float
    already_installed: bool = False
    matched_reason: str = ""
    missing_capability: str = ""
    beginner_friendly: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectedCapability:
    name: str
    kind: str
    path: str
    description: str
    score: float
    why: str
    matched_terms: list[str]
    risk_warning: str
    risk_recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionResult:
    root: str
    project_type: str
    task: str
    local_capability_count: int
    selected_skills: list[SelectedCapability]
    fallback_recommendations: list[Recommendation]
    instruction_file_count: int
    mcp_config_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "project_type": self.project_type,
            "task": self.task,
            "local_capability_count": self.local_capability_count,
            "selected_skills": [item.to_dict() for item in self.selected_skills],
            "fallback_recommendations": [item.to_dict() for item in self.fallback_recommendations],
            "instruction_file_count": self.instruction_file_count,
            "mcp_config_count": self.mcp_config_count,
        }


@dataclass(frozen=True)
class ActivationPlan:
    mode: str
    task: str
    selected_skills: list[SelectedCapability]
    fallback_recommendations: list[Recommendation]
    steps: list[str]
    safety_notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "task": self.task,
            "selected_skills": [item.to_dict() for item in self.selected_skills],
            "fallback_recommendations": [item.to_dict() for item in self.fallback_recommendations],
            "steps": self.steps,
            "safety_notes": self.safety_notes,
        }


@dataclass(frozen=True)
class ProjectProfile:
    project_type: str
    languages: list[str]
    frameworks: list[str]
    package_managers: list[str]
    test_tools: list[str]
    build_tools: list[str]
    doc_tools: list[str]
    ml_tools: list[str]
    frontend_tools: list[str]
    backend_tools: list[str]
    ci_tools: list[str]
    important_files: list[str]
    directory_signals: list[str]
    dependency_keywords: list[str]
    task_keywords: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NetworkStatus:
    online_enabled: bool
    provider: str
    rate_limit_remaining: int | None = None
    used_cache: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OnlineSkillCandidate:
    name: str
    source: str
    source_type: str
    url: str
    description: str
    stars: int
    updated_at: str
    license: str | None
    topics: list[str]
    default_branch: str
    matched_query: str
    has_skill_md: str
    skill_md_paths: list[str]
    readme_mentions_skill: bool
    project_type_match: bool
    task_match: bool
    framework_match: bool
    language_match: bool
    tool_match: bool
    matched_project_signals: list[str]
    matched_reason: str
    quality_score: float
    project_relevance_score: float
    skill_validity_score: float
    freshness_score: float
    trust_score: float
    safety_score: float
    final_score: float
    install_target: str
    install_preview: str
    safety_note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InstallSuggestion:
    candidate_name: str
    url: str
    install_target: str
    install_preview: str
    safety_note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OnlineDiscoveryResult:
    project_profile: ProjectProfile
    local_selected_skills: list[SelectedCapability]
    online_candidates: list[OnlineSkillCandidate]
    fallback_recommendations: list[Recommendation]
    network_status: NetworkStatus
    used_cache: bool
    errors: list[str]
    task: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_profile": self.project_profile.to_dict(),
            "local_selected_skills": [item.to_dict() for item in self.local_selected_skills],
            "online_candidates": [item.to_dict() for item in self.online_candidates],
            "fallback_recommendations": [item.to_dict() for item in self.fallback_recommendations],
            "network_status": self.network_status.to_dict(),
            "used_cache": self.used_cache,
            "errors": self.errors,
            "task": self.task,
        }

    @property
    def candidates(self) -> list[OnlineSkillCandidate]:
        return self.online_candidates


@dataclass(frozen=True)
class DoctorResult:
    codex_home: str
    codex_home_detected: bool
    codex_agents_md_exists: bool
    installed_as_user_skill: bool
    installed_as_repo_skill: bool
    cli_command_available: bool
    python_module_available: bool
    git_available: bool
    github_token_detected: bool
    online_cache_location: str
    recommended_next_step: str
    codex_can_discover_skill: bool = False
    fallback_command: str = "py -m agent_skill_router.cli"
    scripts_dir: str = ""
    scripts_dir_in_path: bool = False
    path_fix_command: str = ""
    git_blocking: bool = False
    git_impact: list[str] = field(default_factory=list)
    recommended_next_steps: list[str] = field(default_factory=list)
    user_skill_update_available: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["core_status"] = {
            "python_module_available": self.python_module_available,
            "installed_as_user_skill": self.installed_as_user_skill,
            "installed_as_repo_skill": self.installed_as_repo_skill,
            "codex_can_discover_skill": self.codex_can_discover_skill,
            "codex_agents_md_exists": self.codex_agents_md_exists,
            "user_skill_update_available": self.user_skill_update_available,
        }
        data["cli_status"] = {
            "command_available": self.cli_command_available,
            "fallback_command": self.fallback_command,
            "scripts_dir": self.scripts_dir,
            "scripts_dir_in_path": self.scripts_dir_in_path,
            "path_fix_command": self.path_fix_command,
        }
        data["git_status"] = {
            "git_available": self.git_available,
            "blocking": self.git_blocking,
            "impact": self.git_impact,
        }
        return data


@dataclass(frozen=True)
class BootstrapResult:
    status: str
    source: str
    target: str
    dry_run: bool
    force: bool
    message: str
    already_installed: bool = False
    update_available: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GuidanceSetupResult:
    status: str
    path: str
    dry_run: bool
    remove: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InstallCandidate:
    id: int
    name: str
    url: str
    skill_md_paths: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InstallPlan:
    candidate: InstallCandidate
    selected_skill_path: str
    files: list[str]
    install_target: str
    risk_level: str
    risk_summary: list[str]
    dry_run: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InstallResult:
    status: str
    candidate: InstallCandidate
    selected_skill_path: str
    files: list[str]
    install_target: str
    risk_level: str
    risk_summary: list[str]
    message: str
    next_steps: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RiskFinding:
    rule_id: str
    severity: str
    file: str
    line: int | None
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RiskResult:
    path: str
    level: str
    findings: list[RiskFinding]
    files: list[str]
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "level": self.level,
            "findings": [item.to_dict() for item in self.findings],
            "files": self.files,
            "recommendation": self.recommendation,
        }

    @property
    def reasons(self) -> list[str]:
        return [finding.reason for finding in self.findings] or [self.recommendation]

    @property
    def scanned_files(self) -> list[str]:
        return self.files
