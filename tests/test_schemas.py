import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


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


def test_json_examples_validate_against_schemas():
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "docs" / "schemas"
    schemas = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in schema_dir.glob("*.schema.json")
    }
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
    )
    examples = {
        "example-scan.json": "scan.schema.json",
        "example-recommend.json": "recommend.schema.json",
        "example-select.json": "select.schema.json",
        "example-activate.json": "activate.schema.json",
        "example-discover-online.json": "discover.schema.json",
        "example-doctor.json": "doctor.schema.json",
        "example-doctor-windows-path-missing.json": "doctor.schema.json",
        "example-bootstrap.json": "bootstrap.schema.json",
        "example-install-plan.json": "install-skill.schema.json",
    }

    for example_name, schema_name in examples.items():
        instance = json.loads((root / "examples" / example_name).read_text(encoding="utf-8"))
        Draft202012Validator(schemas[schema_name], registry=registry).validate(instance)
