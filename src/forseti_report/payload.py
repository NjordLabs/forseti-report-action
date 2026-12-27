"""Payload construction and guardrails gitlink resolution."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from forseti_report import __version__

DEFAULT_GUARDRAILS_PATH = "docs/guardrails"
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")


def normalize_guardrails_path(path: str) -> str:
    """Remove trailing slashes from the submodule path.

    Args:
        path (str): Value of the ``guardrails-path`` input.

    Returns:
        str: The path, or ``docs/guardrails`` when nothing is left.
    """
    return path.strip().rstrip("/") or DEFAULT_GUARDRAILS_PATH


def parse_git_ls_tree(output: str) -> str | None:
    """Extract a 40-character gitlink commit SHA from ``git ls-tree`` output.

    Args:
        output (str): Raw stdout from ``git ls-tree HEAD -- <path>``.

    Returns:
        str | None: Lowercase 40-character commit SHA if a gitlink entry was found, else ``None``.
    """
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[1] == "commit" and SHA40_RE.match(parts[2]):
            return parts[2]
    return None


def _read_submodule_head(repo_root: Path, guardrails_path: str) -> str | None:
    head_path = repo_root / ".git" / "modules" / guardrails_path / "HEAD"
    if not head_path.is_file():
        return None
    sha = head_path.read_text(encoding="utf-8").strip().lower()
    return sha if SHA40_RE.match(sha) else None


def resolve_gitlink(
    repo_root: Path,
    guardrails_path: str,
    *,
    preset_commit: str = "",
    runner: Callable[[Path, str], str] | None = None,
) -> str | None:
    """Resolve the guardrails submodule commit SHA without checking out the submodule.

    Args:
        repo_root (Path): Repository working tree root.
        guardrails_path (str): Relative path to the guardrails gitlink (e.g. ``docs/guardrails``).
        preset_commit (str): Optional pre-resolved commit SHA (e.g. from ``action.yml``).
        runner (Callable[[Path, str], str] | None): Optional injectable function
            returning ``git ls-tree`` stdout.

    Returns:
        str | None: 40-character commit SHA, or ``None`` if no gitlink exists.
    """
    candidate = preset_commit.strip().lower()
    if SHA40_RE.match(candidate):
        return candidate
    if runner is not None:
        return parse_git_ls_tree(runner(repo_root, guardrails_path))
    return _read_submodule_head(repo_root, guardrails_path)


def build_payload(
    *,
    deviations: list[dict[str, object]],
    deviations_sha256: str,
    guardrails_commit: str | None,
    guardrails_path: str,
    generator: str = f"forseti-report-action@{__version__}",
) -> dict[str, object]:
    """Assemble the Forseti report v1 JSON payload.

    Args:
        deviations (list[dict[str, object]]): Normalized list of deviation dictionaries.
        deviations_sha256 (str): Hex SHA-256 digest of the deviations YAML file.
        guardrails_commit (str | None): 40-character guardrails gitlink SHA, or ``None``.
        guardrails_path (str): Relative path to the guardrails submodule.
        generator (str): Generator name and version string.

    Returns:
        dict[str, object]: Dictionary matching ``schema/report-v1.schema.json``.
    """
    return {
        "schema_version": 1,
        "generator": generator,
        "guardrails": {
            "commit": guardrails_commit,
            "path": guardrails_path,
        },
        "deviations": deviations,
        "deviations_file_sha256": deviations_sha256,
    }
