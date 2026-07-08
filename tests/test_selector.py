import json

from agent_skill_router.activator import create_activation_plan, render_activation_markdown
from agent_skill_router.cli import main
from agent_skill_router.detector import detect_project
from agent_skill_router.scanner import scan_capabilities
from agent_skill_router.selector import select_capabilities


def _write_skill(root, name: str, description: str) -> None:
    skill = root / ".agents" / "skills" / name / "SKILL.md"
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n# {name}\n",
        encoding="utf-8",
    )


def test_select_picks_most_relevant_skill_from_many(tmp_path):
    _write_skill(tmp_path, "presentation-deck", "Create slides, PowerPoint decks, and presentations.")
    _write_skill(tmp_path, "software-testing", "Create software testing plans, QA reports, and pytest coverage.")
    _write_skill(tmp_path, "docker-helper", "Review Dockerfiles and deployment workflows.")
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="create a software testing report")

    assert result.selected_skills[0].name == "software-testing"
    assert result.selected_skills[0].score > 0.5
    assert result.selected_skills[0].risk_warning in {"low", "medium", "high", "unknown"}


def test_select_testing_task_prioritizes_testing_skill(tmp_path):
    _write_skill(tmp_path, "documentation", "Write README files and developer documentation.")
    _write_skill(tmp_path, "testing-agent", "Software testing strategy, unit tests, QA, pytest, and reports.")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="software testing")

    assert [skill.name for skill in result.selected_skills][:1] == ["testing-agent"]


def test_select_chinese_testing_task_prioritizes_testing_skill(tmp_path):
    _write_skill(tmp_path, "documentation", "Write README files and developer documentation.")
    _write_skill(tmp_path, "testing-agent", "Software testing strategy, unit tests, QA, pytest, and reports.")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="写一份软件测试报告")

    assert [skill.name for skill in result.selected_skills][:1] == ["testing-agent"]


def test_select_rejects_weak_project_only_match_for_unrelated_task():
    from agent_skill_router.models import Capability, DetectionResult, ScanResult

    scan = ScanResult(
        root=".",
        skills=[
            Capability(
                name="python-helper",
                kind="skill",
                path="C:/skills/python-helper/SKILL.md",
                location_type="user",
                metadata={"description": "Python package formatting"},
            )
        ],
        instruction_files=[],
        mcp_configs=[],
        project_files=[],
    )
    detection = DetectionResult("python-package", {"python-package": 3.0}, [])

    result = select_capabilities(detection, scan, task="deploy kubernetes infrastructure")

    assert result.selected_skills == []
    assert result.fallback_recommendations


def test_select_slides_task_prioritizes_presentation_skill(tmp_path):
    _write_skill(tmp_path, "testing-agent", "Software testing strategy and QA reports.")
    _write_skill(tmp_path, "presentation-deck", "Create slides, presentation decks, PPTX, and executive reports.")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="create slides for a report")

    assert result.selected_skills[0].name == "presentation-deck"


def test_presentation_task_matches_ppt_skill(tmp_path):
    _write_skill(tmp_path, "codex-ppt", "Generate polished PPTX decks from project content.")
    _write_skill(tmp_path, "theme-helper", "Apply colors and fonts to generated artifacts.")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="create an academic presentation")

    assert result.selected_skills[0].name == "codex-ppt"


def test_bug_report_phrase_does_not_infer_academic_report(tmp_path):
    _write_skill(
        tmp_path,
        "test-driven-development",
        "Use tests for behavior changes and reproduce each bug report before fixing it.",
    )

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="write a software testing report")

    assert "report" not in result.selected_skills[0].matched_terms


def test_high_risk_exact_match_can_outrank_low_risk_generic_skill(tmp_path):
    _write_skill(tmp_path, "codex-ppt", "Generate polished PPTX decks and presentations.")
    script = tmp_path / ".agents" / "skills" / "codex-ppt" / "scripts" / "render.py"
    script.parent.mkdir(parents=True)
    script.write_text("print(os.getenv('OPENAI_API_KEY'))\n", encoding="utf-8")
    _write_skill(tmp_path, "theme-factory", "Apply themes to slides, reports, and documents.")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="create an academic presentation")

    assert result.selected_skills[0].name == "codex-ppt"
    assert result.selected_skills[0].risk_warning == "high"


def test_select_returns_fallback_recommendations_when_no_skill(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    result = select_capabilities(detection, scan, task="software testing")

    assert result.selected_skills == []
    assert result.fallback_recommendations


def test_activate_generates_markdown_with_skill_path_reason_and_steps(tmp_path):
    _write_skill(tmp_path, "testing-agent", "Software testing strategy, QA reports, and pytest coverage.")
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)
    selection = select_capabilities(detection, scan, task="software testing")

    plan = create_activation_plan(selection, task="software testing")
    markdown = render_activation_markdown(plan)

    assert "testing-agent" in markdown
    assert selection.selected_skills[0].path in markdown
    assert "Why this skill was selected" in markdown
    assert "Read the selected `SKILL.md`" in markdown
    assert "risk" in markdown.lower()


def test_activate_json_is_parseable(tmp_path, capsys):
    _write_skill(tmp_path, "testing-agent", "Software testing strategy, QA reports, and pytest coverage.")

    exit_code = main(["--root", str(tmp_path), "activate", "--task", "software testing", "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "selected"
    assert payload["selected_skills"][0]["name"] == "testing-agent"
    assert payload["steps"]
