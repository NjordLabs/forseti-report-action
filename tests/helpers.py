"""Shared helpers that run the CLI against an in-memory issuer and tracker."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from forseti_report.__main__ import RuntimeDeps, run_report

Handler = Callable[[httpx.Request], httpx.Response]


@dataclass
class CliRun:
    """Outcome of one CLI run.

    Attributes:
        code (int): Exit code.
        lines (list[str]): Lines written to stdout.
        summary (str): Text of the step summary.
        audiences (list[str]): Audiences requested from the issuer.
        reports (list[httpx.Request]): Requests that reached the tracker.
    """

    code: int = 0
    lines: list[str] = field(default_factory=list)
    summary: str = ""
    audiences: list[str] = field(default_factory=list)
    reports: list[httpx.Request] = field(default_factory=list)


def access_headers(request: httpx.Request) -> list[str]:
    """List the Cloudflare Access headers of a request.

    Args:
        request (httpx.Request): Request to inspect.

    Returns:
        list[str]: Names of the headers that are present.
    """
    names = ("CF-Access-Client-Id", "CF-Access-Client-Secret")
    return [name for name in names if name in request.headers]


def accepted(_request: httpx.Request) -> httpx.Response:
    """Return the usual answer to a new report.

    Args:
        _request (httpx.Request): Request that is accepted.

    Returns:
        httpx.Response: HTTP 201 with a report id.
    """
    return httpx.Response(201, json={"report_id": "rep-1", "status": "accepted"})


def run_cli(tmp_path: Path, tracker: Handler, env: Mapping[str, str] | None = None) -> CliRun:
    """Run the CLI with a blocking failure policy.

    Args:
        tmp_path (Path): Repository root and location of the summary.
        tracker (Handler): Answers the report requests.
        env (Mapping[str, str] | None): Inputs that replace the defaults.

    Returns:
        CliRun: Exit code and everything the run wrote or sent.
    """
    run = CliRun()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oidc":
            run.audiences.append(request.url.params["audience"])
            assert not access_headers(request)
            return httpx.Response(200, json={"value": "jwt-value"})
        run.reports.append(request)
        return tracker(request)

    summary = tmp_path / "summary.md"
    inputs = {
        "FORSETI_INPUT_URL": "https://forseti.example",
        "FORSETI_INPUT_FAIL_ON_ERROR": "true",
        "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token.example/oidc",
        "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "req",
        "GITHUB_STEP_SUMMARY": str(summary),
        **(env or {}),
    }
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        run.code = run_report(
            inputs,
            repo_root=tmp_path,
            deps=RuntimeDeps(client=client, stdout=run.lines.append, sleeper=lambda _d: None),
        )
    run.summary = summary.read_text(encoding="utf-8")
    return run
