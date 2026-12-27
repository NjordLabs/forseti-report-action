"""Checks of deviation entries against the fields that the tracker accepts."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

# The deviation fields of schema/report-v1.schema.json. A test compares both.
_ID_RE = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]{3}")
_REQUIRED_FIELDS = ("id", "why", "owner", "epic", "review")
_TEXT_FIELDS = (*_REQUIRED_FIELDS, "key", "approved_by", "details")
_VALUE_FIELDS = ("org_default", "repo_value")


def _is_iso_date(text: str) -> bool:
    try:
        return dt.date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _is_scalar_or_text_list(value: object) -> bool:
    if isinstance(value, list):
        return all(isinstance(item, str) for item in value)
    return isinstance(value, (str, int, float))


def _text_problem(name: str, value: object) -> str:
    if not isinstance(value, str) or not value:
        return "must be a text that is not empty"
    if name == "id" and not _ID_RE.fullmatch(value):
        return "must look like PACK-AREA-001"
    if name == "review" and not _is_iso_date(value):
        return "must be a date such as 2027-06-30"
    return ""


def _field_problem(name: str, value: object) -> str:
    if name in _TEXT_FIELDS:
        return _text_problem(name, value)
    if name not in _VALUE_FIELDS:
        return "is not a known field"
    if not _is_scalar_or_text_list(value):
        return "must be a text, a number, a boolean, or a list of texts"
    return ""


def _entry_problems(entry: dict[str, object]) -> list[str]:
    """Return ``field problem`` texts for one entry, without the values."""
    problems = [f".{name} is missing" for name in _REQUIRED_FIELDS if name not in entry]
    if "key" not in entry:
        problems += [f".{name} needs a key" for name in _VALUE_FIELDS if name in entry]
    for name, value in entry.items():
        problem = _field_problem(name, value)
        if problem:
            problems.append(f".{name} {problem}")
    return problems


def check_entries(entries: list[dict[str, object]], path: Path) -> None:
    """Refuse entries that the tracker would refuse, before a token is requested.

    Args:
        entries (list[dict[str, object]]): Entries with dates as text.
        path (Path): File that is named in the message.

    Raises:
        ValueError: If an entry has a missing, unknown, or malformed field.
    """
    problems = [
        f"deviations[{index}]{problem}"
        for index, entry in enumerate(entries)
        for problem in _entry_problems(entry)
    ]
    if problems:
        msg = f"{path}: {'; '.join(problems)}"
        raise ValueError(msg)
