import json
from pathlib import Path


def test_json_schema_files_exist_and_are_readable():
    schema_dir = Path(__file__).resolve().parents[1] / "docs" / "schemas"
    expected = {
        "scan.schema.json",
        "detect.schema.json",
        "recommend.schema.json",
        "report.schema.json",
        "select.schema.json",
        "activate.schema.json",
        "discover.schema.json",
        "doctor.schema.json",
        "bootstrap.schema.json",
        "install-skill.schema.json",
    }

    found = {path.name for path in schema_dir.glob("*.schema.json")}

    assert expected <= found
    for name in expected:
        payload = json.loads((schema_dir / name).read_text(encoding="utf-8"))
        assert payload["$schema"].startswith("https://json-schema.org/")
        assert payload.get("type") in {"object", "array"} or "oneOf" in payload
