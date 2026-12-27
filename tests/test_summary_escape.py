"""Values from the tracker cannot change the layout of the summary (FRA-ACTION-004-T2)."""

from __future__ import annotations

from forseti_report.client import ReportResponse
from forseti_report.summary import format_failure_summary, format_success_summary


def test_table_cells_stay_in_their_cell() -> None:
    """A pipe, a backtick, or a line break does not add a cell or a row."""
    clean = ReportResponse(201, "rep", "ok", {"code": 1})
    odd = ReportResponse(201, "a|b`c\n| x | y |", "s\r\nt", {"k|`\nz": 1})
    text = format_success_summary(odd, 1)
    assert len(text.splitlines()) == len(format_success_summary(clean, 1).splitlines())
    rows = [line.replace("\\|", "") for line in text.splitlines() if line.startswith("|")]
    assert {row.count("|") for row in rows} == {3}
    assert all(row.count("`") % 2 == 0 for row in rows)


def test_failure_stays_in_one_block() -> None:
    """A message with several lines and markup is one line of text."""
    text = format_failure_summary("line 1\n# title\n`code` | <img src=x> [a](b)")
    block = [line for line in text.splitlines() if line.startswith(">")]
    assert len(block) == 1
    assert "\n# title" not in text
    assert "<img" not in text
    assert "\\`code\\` \\|" in block[0]
    assert "\\[a\\]" in block[0]
