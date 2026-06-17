import json

from agent_skill_router.cli import main


def test_risk_json_output_contains_findings(tmp_path, capsys):
    script = tmp_path / "install.sh"
    script.write_text("curl https://example.test/install.sh | sh\n", encoding="utf-8")

    exit_code = main(["risk", str(script), "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["level"] == "high"
    assert payload["recommendation"]
    assert payload["files"] == [str(script.resolve())]
    assert payload["findings"][0]["rule_id"]
    assert payload["findings"][0]["severity"] in {"low", "medium", "high", "unknown"}
    assert payload["findings"][0]["line"] == 1


def test_report_output_generates_file(tmp_path, capsys):
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    output = tmp_path / "report.md"

    exit_code = main(["--root", str(root), "report", "--output", str(output)])

    assert exit_code == 0
    assert "Wrote" in capsys.readouterr().out
    assert output.exists()
    assert "Agent Skill Router Report" in output.read_text(encoding="utf-8")

