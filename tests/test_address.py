"""Tests for the address of the tracker."""

from __future__ import annotations

import pytest

from forseti_report.address import normalize_ingest_url
from forseti_report.text import ReportError


def test_normalize_ingest_url() -> None:
    """URL normalization appends /api/v1/reports and rejects invalid schemes."""
    assert (
        normalize_ingest_url("https://forseti.example") == "https://forseti.example/api/v1/reports"
    )
    assert (
        normalize_ingest_url("https://forseti.example/") == "https://forseti.example/api/v1/reports"
    )
    assert (
        normalize_ingest_url("https://forseti.example/api/v1/reports/")
        == "https://forseti.example/api/v1/reports"
    )
    with pytest.raises(ReportError, match="invalid Forseti URL"):
        normalize_ingest_url("ftp://forseti.example")
    with pytest.raises(ReportError, match="invalid Forseti URL"):
        normalize_ingest_url("/relative/only")


def test_path_prefix_is_kept() -> None:
    """A tracker below a path prefix keeps the prefix, once."""
    expected = "https://host/forseti/api/v1/reports"
    assert normalize_ingest_url("https://host/forseti") == expected
    assert normalize_ingest_url(f"{expected}/") == expected
