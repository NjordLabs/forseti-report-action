"""Runs the shell steps of action.yml with stand-ins for uv (FRA-ACTION-004-T2)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

ACTION = Path(__file__).resolve().parent.parent / "action.yml"
FAKE_UV = """#!/bin/sh
echo "$1" >>"${UV_LOG}"
echo "commit=${FORSETI_GUARDRAILS_COMMIT:-}" >>"${UV_LOG}"
[ "$1" != "${UV_FAILS_ON}" ]
"""


def _steps() -> list[dict[str, object]]:
    raw: object = yaml.safe_load(ACTION.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    steps: object = raw["runs"]["steps"]
    assert isinstance(steps, list)
    return [{str(k): v for k, v in step.items()} for step in steps if isinstance(step, dict)]


def _run(index: int, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    tools = cwd / "bin"
    tools.mkdir(exist_ok=True)
    fake = tools / "uv"
    fake.write_text(FAKE_UV, encoding="utf-8")
    fake.chmod(0o755)
    base = {
        "PATH": f"{tools}:/usr/bin:/bin",
        "UV_LOG": str(cwd / "uv.log"),
        "UV_FAILS_ON": "none",
        "GITHUB_ACTION_PATH": str(cwd),
        "GITHUB_OUTPUT": str(cwd / "output"),
        "UV_OUTCOME": "success",
        "FORSETI_INPUT_GUARDRAILS_PATH": "docs/guardrails",
        "FORSETI_INPUT_FAIL_ON_ERROR": "false",
    }
    return subprocess.run(
        ["bash", "-c", str(_steps()[index]["run"])],
        cwd=cwd,
        env={**base, **env},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "fault", [{"UV_OUTCOME": "failure"}, {"UV_FAILS_ON": "sync"}], ids=["setup", "sync"]
)
@pytest.mark.parametrize(("blocking", "code"), [("false", 0), ("true", 1), ("True", 1)])
def test_environment_failure_follows_fail_on_error(
    tmp_path: Path, fault: dict[str, str], blocking: str, code: int
) -> None:
    """A failed download warns by default and fails only when asked to."""
    done = _run(-1, tmp_path, {**fault, "FORSETI_INPUT_FAIL_ON_ERROR": blocking})
    assert done.returncode == code, done.stderr
    assert ("::error::" if code else "::warning::") in done.stdout
    assert not (tmp_path / "uv.log").exists() or "run" not in (tmp_path / "uv.log").read_text(
        encoding="utf-8"
    )


def test_report_failure_keeps_its_exit_code(tmp_path: Path) -> None:
    """The exit code of the report itself reaches the job."""
    assert _run(-1, tmp_path, {"UV_FAILS_ON": "run"}).returncode == 1


def test_setup_step_cannot_fail_the_job() -> None:
    """The step that downloads uv leaves the decision to the last step."""
    setup = [step for step in _steps() if "setup-uv" in str(step.get("uses"))]
    assert setup[0]["continue-on-error"] is True


@pytest.mark.parametrize("path", ["docs/guardrails", "docs/guardrails/", "docs/guardrails//"])
def test_gitlink_is_found_for_every_spelling(tmp_path: Path, path: str) -> None:
    """A trailing slash does not lose the commit of the submodule."""
    sha = "8dc0fe022d8a87232ed30ecd394295bd99d2864b"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(tmp_path)]
    for args in (
        ["init", "-q"],
        ["update-index", "--add", "--cacheinfo", f"160000,{sha},docs/guardrails"],
        ["commit", "-q", "-m", "x"],
    ):
        subprocess.run([*git, *args], check=True, capture_output=True)
    done = _run(-1, tmp_path, {"FORSETI_INPUT_GUARDRAILS_PATH": path})
    assert done.returncode == 0, done.stderr
    assert f"commit={sha}" in (tmp_path / "uv.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("blocking", ["true", "TRUE"])
def test_missing_permission_is_blocking_in_any_case(tmp_path: Path, blocking: str) -> None:
    """The first step reads fail-on-error like the program does."""
    assert _run(0, tmp_path, {"INPUT_FAIL_ON_ERROR": blocking}).returncode == 1
