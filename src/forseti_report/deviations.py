"""Loading of the deviations file."""

from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path

import yaml

from forseti_report.deviation_fields import check_entries

EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()


def normalize_dates(value: object) -> object:
    """Recursively convert YAML dates and timestamps to ``YYYY-MM-DD`` strings.

    Args:
        value (object): Parsed YAML scalar, mapping, or sequence.

    Returns:
        object: Value in which every date is text. The report has no field with a time.
    """
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): normalize_dates(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize_dates(v) for v in value]
    return value


def _parse_yaml(text: str, path: Path) -> object:
    """Parse YAML, and name only the position of an error."""
    try:
        parsed: object = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = exc.problem_mark if isinstance(exc, yaml.MarkedYAMLError) else None
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        msg = f"{path}: invalid YAML{where}"
        raise ValueError(msg) from exc
    return parsed


def _extract_deviation_entries(parsed: object, path: Path) -> list[dict[str, object]]:
    if parsed is None:
        return []
    if not isinstance(parsed, dict):
        msg = f"{path}: expected a YAML mapping"
        raise ValueError(msg)

    entries = parsed.get("deviations")
    if entries is None:
        return []
    if not isinstance(entries, list):
        msg = f"{path}: expected 'deviations' to be a list"
        raise ValueError(msg)

    normalized: list[dict[str, object]] = []
    for entry in entries:
        item = normalize_dates(entry)
        if not isinstance(item, dict):
            msg = f"{path}: every deviation entry must be a mapping"
            raise ValueError(msg)
        normalized.append({str(k): v for k, v in item.items()})
    return normalized


def load_deviations(path: Path) -> tuple[list[dict[str, object]], str]:
    """Load deviations from a YAML file and return normalized entries and SHA-256.

    A missing file is valid and returns an empty deviation list with the SHA-256
    of empty bytes, because reporting zero deviations is meaningful state.

    Args:
        path (Path): Path to ``docs/guardrail-deviations.yml``.

    Returns:
        tuple[list[dict[str, object]], str]: Tuple of ``(deviations, sha256_hex)``.
    """
    if not path.exists():
        return [], EMPTY_SHA256

    raw_bytes = path.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    entries = _extract_deviation_entries(_parse_yaml(raw_bytes.decode("utf-8"), path), path)
    check_entries(entries, path)
    return entries, digest
