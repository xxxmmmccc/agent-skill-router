from agent_skill_router.models import Capability, DetectionResult, ScanResult
from agent_skill_router.recommender import recommend_capabilities


def test_recommends_testing_skill_for_testing_task():
    scan = ScanResult(root=".", skills=[], instruction_files=[], mcp_configs=[], project_files=[])
    detection = DetectionResult(primary_type="python-package", scores={"python-package": 1.0}, evidence=[])

    recs = recommend_capabilities(detection, scan, task="write software testing document", limit=5)

    assert any("testing" in rec.name or rec.category == "software-testing" for rec in recs)


def test_recommends_testing_skill_for_chinese_testing_task():
    scan = ScanResult(root=".", skills=[], instruction_files=[], mcp_configs=[], project_files=[])
    detection = DetectionResult(primary_type="unknown", scores={"unknown": 0.0}, evidence=[])

    recs = recommend_capabilities(detection, scan, task="写一份软件测试报告", limit=3)

    assert recs[0].category == "software-testing"


def test_marks_existing_related_skill_without_duplicate_install():
    scan = ScanResult(
        root=".",
        skills=[
            Capability(
                name="software-testing-skill",
                kind="skill",
                path="/tmp/.agents/skills/software-testing-skill/SKILL.md",
                location_type="project",
                metadata={},
            )
        ],
        instruction_files=[],
        mcp_configs=[],
        project_files=[],
    )
    detection = DetectionResult(primary_type="software-testing", scores={"software-testing": 1.0}, evidence=[])

    recs = recommend_capabilities(detection, scan, task="testing", limit=3)

    existing = [rec for rec in recs if rec.name == "software-testing-skill"]
    assert existing
    assert existing[0].already_installed is True
    assert "no install needed" in existing[0].safety_note


def test_recommendation_explains_matching_and_missing_capability():
    scan = ScanResult(root=".", skills=[], instruction_files=[], mcp_configs=[], project_files=[])
    detection = DetectionResult(primary_type="python-package", scores={"python-package": 1.0}, evidence=[])

    recs = recommend_capabilities(detection, scan, task="write software testing document", limit=1)

    assert recs[0].already_installed is False
    assert recs[0].matched_reason
    assert recs[0].missing_capability
    assert isinstance(recs[0].beginner_friendly, bool)
