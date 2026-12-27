"""Regression tests for the answers of the tracker (FRA-ACTION-004)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from tests.helpers import run_cli


@pytest.mark.parametrize("value", ["not-a-number", True, None, [1], {"a": 1}, 1.5])
def test_odd_findings_do_not_turn_success_into_failure(tmp_path: Path, value: object) -> None:
    """A stored report is a success, whatever the counts look like."""
    reply = {"report_id": "rep-1", "status": "accepted", "findings_summary": {"x": value, "y": 2}}
    run = run_cli(tmp_path, lambda _r: httpx.Response(201, json=reply))
    assert run.code == 0, run.lines
    assert "`y`: 2" in run.summary
    assert "`x`" not in run.summary


def test_rejection_shows_the_reason_of_the_tracker(tmp_path: Path) -> None:
    """The problem code and detail reach the log, without a workflow command."""
    problem = {"code": "claim_mismatch", "detail": "owner not allowed\n::set-output name=a::b"}
    run = run_cli(tmp_path, lambda _r: httpx.Response(403, json=problem))
    assert run.code == 1
    assert len(run.reports) == 1
    assert "HTTP 403: claim_mismatch: owner not allowed" in run.lines[-1]
    assert not [line for line in run.lines if line.startswith("::set-output")]
    assert "\n" not in run.lines[-1]


def test_rejection_reason_never_repeats_the_token(tmp_path: Path) -> None:
    """A tracker or proxy that echoes the token does not leak it."""
    run = run_cli(tmp_path, lambda _r: httpx.Response(401, json={"detail": "bad jwt-value"}))
    assert run.lines[0] == "::add-mask::jwt-value"
    assert "jwt-value" not in "".join(run.lines[1:]) + run.summary


def test_redirect_is_final_and_names_the_cause(tmp_path: Path) -> None:
    """A login page in front of the tracker is not retried."""
    login = {"Location": "https://login.example/"}
    run = run_cli(tmp_path, lambda _r: httpx.Response(302, headers=login))
    assert run.code == 1
    assert len(run.reports) == 1
    assert "redirect" in run.lines[-1]


def test_success_line_is_plain_text(tmp_path: Path) -> None:
    """The success line keeps a percent sign and cannot start a command."""
    reply = {"report_id": "50%\n::error::x", "status": "accepted"}
    run = run_cli(tmp_path, lambda _r: httpx.Response(201, json=reply))
    assert "report_id=50% ::error::x" in run.lines[-1]
    assert "\n" not in run.lines[-1]
