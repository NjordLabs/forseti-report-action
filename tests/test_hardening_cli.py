"""Regression tests for the inputs and the address of the CLI (FRA-ACTION-004)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.helpers import accepted, run_cli


@pytest.mark.parametrize(
    ("url", "audience"),
    [
        ("https://forseti.example", "https://forseti.example"),
        ("https://forseti.example/", "https://forseti.example"),
        ("https://Forseti.Example/api/v1/reports", "https://forseti.example"),
        ("https://forseti.example:8443/prefix", "https://forseti.example:8443"),
        ("http://127.0.0.1:18080/", "http://127.0.0.1:18080"),
        ("http://[::1]:18080", "http://[::1]:18080"),
    ],
)
def test_default_audience_is_the_origin(tmp_path: Path, url: str, audience: str) -> None:
    """Every spelling of one address asks for the same audience."""
    run = run_cli(tmp_path, accepted, {"FORSETI_INPUT_URL": url})
    assert run.code == 0, run.lines
    assert run.audiences == [audience]


def test_explicit_audience_is_kept(tmp_path: Path) -> None:
    """A configured audience is used as it is."""
    run = run_cli(tmp_path, accepted, {"FORSETI_INPUT_AUDIENCE": "https://aud.example/x"})
    assert run.audiences == ["https://aud.example/x"]


@pytest.mark.parametrize(
    "url",
    [
        "http://forseti.example",
        "http://127.0.0.1@forseti.example",
        "http://localhost.example",
        "http://10.0.0.5:8000",
    ],
)
def test_plain_http_is_refused_before_a_token_is_requested(tmp_path: Path, url: str) -> None:
    """A token never travels without TLS, except to the same machine."""
    run = run_cli(tmp_path, accepted, {"FORSETI_INPUT_URL": url})
    assert run.code == 1
    assert not run.audiences
    assert not run.reports
    assert "https" in run.lines[-1]


def test_unusable_address_is_a_reported_failure(tmp_path: Path) -> None:
    """An address that the HTTP client rejects does not end in a traceback."""
    env = {"FORSETI_INPUT_URL": "https://forseti.example:99999"}
    run = run_cli(tmp_path, accepted, env)
    assert run.code == 1
    assert run.lines[-1].startswith("::error::")
    env["FORSETI_INPUT_FAIL_ON_ERROR"] = "false"
    assert run_cli(tmp_path, accepted, env).code == 0


def test_invalid_yaml_is_reported_without_its_content(tmp_path: Path) -> None:
    """A YAML error names the position and not the text of the file."""
    path = tmp_path / "docs/guardrail-deviations.yml"
    path.parent.mkdir()
    path.write_text("deviations:\n  - id: [secret-looking\n", encoding="utf-8")
    run = run_cli(tmp_path, accepted)
    assert run.code == 1
    assert "invalid YAML (line 3" in run.lines[-1]
    assert "secret-looking" not in "".join(run.lines) + run.summary
    assert not run.audiences


def test_invalid_entry_is_reported_before_a_token_is_requested(tmp_path: Path) -> None:
    """The message names the entry and the field that the tracker would refuse."""
    path = tmp_path / "docs/guardrail-deviations.yml"
    path.parent.mkdir()
    path.write_text(
        "deviations:\n  - {id: PY-TEST-002, why: w, owner: o, epic: E-1, review: soon}\n",
        encoding="utf-8",
    )
    run = run_cli(tmp_path, accepted)
    assert run.code == 1
    assert "deviations[0].review" in run.lines[-1]
    assert not run.audiences


@pytest.mark.parametrize("path", ["docs/guardrails/", "docs/guardrails//", "", "/"])
def test_guardrails_path_has_no_trailing_slash(tmp_path: Path, path: str) -> None:
    """The report names the same folder for every spelling of it."""
    run = run_cli(tmp_path, accepted, {"FORSETI_INPUT_GUARDRAILS_PATH": path})
    expected = json.dumps({"guardrails": {"commit": None, "path": "docs/guardrails"}})
    assert expected.strip("{}").encode() in run.reports[0].content
