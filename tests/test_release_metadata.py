import tomllib
from pathlib import Path

from agent_skill_router import __version__
from agent_skill_router.online import USER_AGENT


def test_package_version_and_user_agent_are_consistent():
    root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["project"]["version"] == __version__
    assert f"agent-skill-router/{__version__}" in USER_AGENT
    assert "github.com/xxxmmmccc/agent-skill-router" in USER_AGENT
    assert "your-org" not in USER_AGENT


def test_readme_and_skill_explain_refined_routing_and_safety():
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    skill = (root / "skills" / "agent-skill-router" / "SKILL.md").read_text(encoding="utf-8")

    for text in (readme, skill):
        assert "concrete skill" in text.lower()
        assert "download limits" in text.lower()
        assert "Windows and Node" in text
        assert "cannot prove safety" in text
