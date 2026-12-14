import json
from pathlib import Path

from erpnext_egypt_compliance import hooks


def test_custom_field_fixture_names_are_in_export_filter():
    fixture_path = Path(hooks.__file__).with_name("fixtures") / "custom_field.json"
    records = json.loads(fixture_path.read_text(encoding="utf-8"))
    custom_field_fixture = next(fixture for fixture in hooks.fixtures if fixture["dt"] == "Custom Field")
    export_names = next(
        names for field, operator, names in custom_field_fixture["filters"] if (field, operator) == ("name", "in")
    )

    missing_names = {record["name"] for record in records} - set(export_names)
    assert not missing_names, f"Custom Field names missing from the hooks export filter: {sorted(missing_names)}"
