from agent_skill_router.detector import detect_project
from agent_skill_router.scanner import scan_capabilities


def test_detects_python_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "src").mkdir()

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detected = detect_project(tmp_path, scan)

    assert detected.primary_type == "python-package"
    assert detected.scores["python-package"] > 0


def test_detects_web_frontend_project(tmp_path):
    (tmp_path / "package.json").write_text(
        '{"dependencies":{"react":"latest","vite":"latest"}}',
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detected = detect_project(tmp_path, scan)

    assert detected.primary_type == "web-frontend"
    assert detected.scores["web-frontend"] > detected.scores["node-backend"]


def test_ci_marker_does_not_override_python_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    workflow = tmp_path / ".github" / "workflows"
    workflow.mkdir(parents=True)

    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detected = detect_project(tmp_path, scan)

    assert detected.primary_type == "python-package"
    assert detected.scores["python-package"] > detected.scores["devops"]
