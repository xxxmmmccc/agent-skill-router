from agent_skill_router.detector import detect_project
from agent_skill_router.project_profile import build_project_profile
from agent_skill_router.scanner import scan_capabilities


def test_project_profile_detects_python_pytest_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname='demo'\ndependencies=['pytest']\n",
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)

    profile = build_project_profile(tmp_path, scan, detection, task="write tests")

    assert profile.project_type == "python-package"
    assert "python" in profile.languages
    assert "pytest" in profile.test_tools
    assert "pip" in profile.package_managers
    assert {"python", "pytest", "package"} <= set(profile.task_keywords)


def test_project_profile_normalizes_chinese_task_keywords(tmp_path):
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)

    profile = build_project_profile(tmp_path, scan, detection, task="写一份软件测试报告")

    assert "testing" in profile.task_keywords
    assert "report" in profile.task_keywords


def test_project_profile_detects_react_vite_playwright_project(tmp_path):
    (tmp_path / "package.json").write_text(
        '{"dependencies":{"react":"latest","vite":"latest"},"devDependencies":{"@playwright/test":"latest","typescript":"latest"}}',
        encoding="utf-8",
    )
    (tmp_path / "vite.config.ts").write_text("export default {}", encoding="utf-8")
    (tmp_path / "playwright.config.ts").write_text("export default {}", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    (src / "App.tsx").write_text("export function App() { return null }", encoding="utf-8")
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)

    profile = build_project_profile(tmp_path, scan, detection, task="write Playwright tests")

    assert profile.project_type == "web-frontend"
    assert {"typescript", "javascript"} <= set(profile.languages)
    assert {"react", "vite"} <= set(profile.frameworks)
    assert "playwright" in profile.test_tools
    assert "npm" in profile.package_managers
    assert {"frontend", "react", "vite", "playwright"} <= set(profile.task_keywords)


def test_project_profile_detects_machine_learning_project(tmp_path):
    (tmp_path / "requirements.txt").write_text("pandas\nscikit-learn\ntorch\n", encoding="utf-8")
    (tmp_path / "notebooks").mkdir()
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)

    profile = build_project_profile(tmp_path, scan, detection, task="train sklearn model")

    assert profile.project_type == "machine-learning"
    assert "python" in profile.languages
    assert {"pandas", "sklearn", "torch"} <= set(profile.ml_tools)
    assert "jupyter" in profile.doc_tools
    assert {"machine-learning", "python", "notebook", "pandas", "sklearn"} <= set(profile.task_keywords)


def test_project_profile_ignores_typescript_files_inside_node_modules(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies":{}}', encoding="utf-8")
    generated = tmp_path / "node_modules" / "demo" / "index.ts"
    generated.parent.mkdir(parents=True)
    generated.write_text("export {}", encoding="utf-8")
    scan = scan_capabilities(tmp_path, home=tmp_path / "home")
    detection = detect_project(tmp_path, scan)

    profile = build_project_profile(tmp_path, scan, detection)

    assert "typescript" not in profile.languages
