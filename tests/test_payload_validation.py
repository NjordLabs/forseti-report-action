"""The local checks agree with the published schema (FRA-ACTION-004-T2)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import jsonschema
import pytest
import yaml

from forseti_report.deviations import load_deviations, normalize_dates
from forseti_report.payload import build_payload

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema/report-v1.schema.json"
VALID: dict[str, object] = {
    "id": "PY-TEST-002",
    "why": "Synthetic",
    "owner": "owner",
    "epic": "TEST-001",
    "review": dt.date(2027, 6, 4),
}


def _schema_accepts(entry: dict[str, object]) -> bool:
    raw: object = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    schema: dict[str, object] = {str(k): v for k, v in raw.items()}
    normalized = normalize_dates(entry)
    assert isinstance(normalized, dict)
    payload = build_payload(
        deviations=[{str(k): v for k, v in normalized.items()}],
        deviations_sha256="0" * 64,
        guardrails_commit=None,
        guardrails_path="docs/guardrails",
    )
    checker = jsonschema.FormatChecker()
    return jsonschema.Draft202012Validator(schema, format_checker=checker).is_valid(payload)


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"review": dt.datetime(2027, 1, 2, 3, 4, tzinfo=dt.UTC)},
        {"review": "2027-02-30"},
        {"review": "soon"},
        {"review": None},
        {"id": "lower-001"},
        {"id": "PY-TEST-2"},
        {"id": 7},
        {"why": ""},
        {"why": None},
        {"owner": 3},
        {"key": "branch_coverage", "org_default": 95, "repo_value": 90.5},
        {"key": "tools", "org_default": ["a", "b"], "repo_value": True},
        {"key": "tools", "org_default": [1]},
        {"key": "tools", "org_default": {"a": 1}},
        {"key": ""},
        {"org_default": 95},
        {"repo_value": 90},
        {"details": "text", "approved_by": "Lead"},
        {"details": ""},
        {"unknown": "x"},
    ],
    ids=str,
)
def test_local_checks_match_the_schema(tmp_path: Path, change: dict[str, object]) -> None:
    """An entry fails locally exactly when the tracker would refuse it."""
    entry = {**VALID, **change}
    path = tmp_path / "deviations.yml"
    path.write_text(yaml.safe_dump({"deviations": [entry]}), encoding="utf-8")
    if _schema_accepts(entry):
        assert len(load_deviations(path)[0]) == 1
        return
    with pytest.raises(ValueError, match=r"deviations\[0\]"):
        load_deviations(path)


@pytest.mark.parametrize("name", ["id", "why", "owner", "epic", "review"])
def test_missing_field_is_named(tmp_path: Path, name: str) -> None:
    """The message names the missing field."""
    entry = {key: value for key, value in VALID.items() if key != name}
    path = tmp_path / "deviations.yml"
    path.write_text(yaml.safe_dump({"deviations": [entry]}), encoding="utf-8")
    with pytest.raises(ValueError, match=rf"deviations\[0\]\.{name}"):
        load_deviations(path)
