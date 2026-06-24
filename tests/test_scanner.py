import json

from agent_skill_router.scanner import parse_skill_frontmatter, scan_capabilities


def test_scan_finds_skill_file(tmp_path):
    skill = tmp_path / ".agents" / "skills" / "demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: demo\nsummary: Demo skill\n---\n# Demo\n",
        encoding="utf-8",
    )

    result = scan_capabilities(tmp_path, home=tmp_path / "home")

    assert [item.name for item in result.skills] == ["demo"]
    assert result.skills[0].location_type == "project"
    assert result.skills[0].path.replace("\\", "/").endswith(".agents/skills/demo/SKILL.md")


def test_parse_skill_frontmatter():
    parsed = parse_skill_frontmatter("---\nname: demo\ndescription: Test\n---\n# Body\n")

    assert parsed["name"] == "demo"
    assert parsed["description"] == "Test"


def test_scan_json_is_serializable(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")

    result = scan_capabilities(tmp_path, home=tmp_path / "home")

    payload = json.dumps(result.to_dict())
    assert json.loads(payload)["instruction_files"][0]["kind"] == "agents"


def test_scan_finds_agent_file(tmp_path):
    agent = tmp_path / ".agents" / "agents" / "reviewer" / "AGENT.md"
    agent.parent.mkdir(parents=True)
    agent.write_text(
        "---\nname: reviewer\ndescription: Review code changes\n---\n# Reviewer\n",
        encoding="utf-8",
    )

    result = scan_capabilities(tmp_path, home=tmp_path / "home")

    assert result.skills[0].name == "reviewer"
    assert result.skills[0].kind == "agent"


def test_scan_finds_codex_user_skill(tmp_path):
    skill = tmp_path / "home" / ".codex" / "skills" / "codex-demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: codex-demo\ndescription: Codex user skill\n---\n",
        encoding="utf-8",
    )

    result = scan_capabilities(tmp_path / "project", home=tmp_path / "home")

    assert [item.name for item in result.skills] == ["codex-demo"]
    assert result.skills[0].location_type == "user"


def test_scan_deduplicates_default_and_explicit_codex_home(tmp_path, monkeypatch):
    codex_home = tmp_path / "home" / ".codex"
    skill = codex_home / "skills" / "codex-demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: codex-demo\n---\n", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(codex_home))

    result = scan_capabilities(tmp_path / "project", home=tmp_path / "home")

    assert [item.name for item in result.skills] == ["codex-demo"]
