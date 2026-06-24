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
