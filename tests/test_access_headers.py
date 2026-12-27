"""Tests for the optional Cloudflare Access service token (FRA-ACTION-004-T3)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from forseti_report.__main__ import config_from_env
from tests.helpers import accepted, access_headers, run_cli

CLIENT_ID = "synthetic-id.access"
CLIENT_SECRET = "synthetic-access-value"
BOTH = {
    "FORSETI_INPUT_CF_ACCESS_CLIENT_ID": CLIENT_ID,
    "FORSETI_INPUT_CF_ACCESS_CLIENT_SECRET": CLIENT_SECRET,
}


def test_both_inputs_send_both_headers(tmp_path: Path) -> None:
    """The tracker request has the headers, and the secret is masked first."""
    run = run_cli(tmp_path, accepted, BOTH)
    assert run.code == 0, run.lines
    assert run.reports[0].headers["CF-Access-Client-Id"] == CLIENT_ID
    assert run.reports[0].headers["CF-Access-Client-Secret"] == CLIENT_SECRET
    assert run.lines[0] == f"::add-mask::{CLIENT_SECRET}"
    assert CLIENT_SECRET not in "".join(run.lines[1:]) + run.summary


def test_no_input_leaves_the_request_unchanged(tmp_path: Path) -> None:
    """Without the inputs there is no header, no mask, and no warning."""
    run = run_cli(tmp_path, accepted)
    assert not access_headers(run.reports[0])
    assert run.lines[0] == "::add-mask::jwt-value"
    assert not [line for line in run.lines if line.startswith("::warning::")]


@pytest.mark.parametrize("name", list(BOTH))
def test_one_input_sends_nothing_and_warns(tmp_path: Path, name: str) -> None:
    """Half a service token is not sent."""
    run = run_cli(tmp_path, accepted, {name: BOTH[name]})
    assert run.code == 0
    assert not access_headers(run.reports[0])
    assert [line for line in run.lines if line.startswith("::warning::")]
    shown = [line for line in run.lines if not line.startswith("::add-mask::")]
    assert CLIENT_SECRET not in "".join(shown) + run.summary


def test_echoed_secret_is_redacted(tmp_path: Path) -> None:
    """A proxy that repeats the secret in its answer does not leak it."""
    reply = httpx.Response(403, json={"detail": f"bad {CLIENT_SECRET}"})
    run = run_cli(tmp_path, lambda _r: reply, BOTH)
    assert run.code == 1
    assert CLIENT_SECRET not in "".join(run.lines[1:]) + run.summary


def test_secret_is_not_in_the_configuration_text(tmp_path: Path) -> None:
    """A logged configuration object does not show the secret."""
    cfg = config_from_env({"FORSETI_INPUT_URL": "https://forseti.example", **BOTH}, tmp_path)
    assert CLIENT_SECRET not in repr(cfg)
