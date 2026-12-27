"""Tests for the wait between two attempts (FRA-ACTION-004-T2)."""

from __future__ import annotations

import httpx
import pytest

from forseti_report.client import PostOptions, post_report

NOW = 1_800_000_000.0  # Fri, 15 Jan 2027 08:00:00 GMT


def _first_delay(header: str | None, jitter: float) -> float:
    delays: list[float] = []
    replies = iter(
        [
            httpx.Response(429, headers={} if header is None else {"Retry-After": header}),
            httpx.Response(200, json={}),
        ]
    )
    with httpx.Client(transport=httpx.MockTransport(lambda _r: next(replies))) as client:
        post_report(
            url="https://forseti.example",
            token_provider=lambda: "tok",
            payload={},
            client=client,
            options=PostOptions(sleeper=delays.append, jitter=lambda: jitter, clock=lambda: NOW),
        )
    return delays[0]


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("Fri, 15 Jan 2027 08:00:30 GMT", 30.0),
        ("Fri, 15 Jan 2027 09:00:00 GMT", 60.0),
        ("Fri, 15 Jan 2027 07:00:00 GMT", 0.0),
        ("Fri, 15 Jan 2027 08:00:30", 30.0),
        ("Fri, 99 Jan 2027 08:00:30 GMT", 1.0),
        ("5", 5.0),
        (None, 1.0),
    ],
)
def test_retry_after_accepts_both_forms(header: str | None, expected: float) -> None:
    """A date is a wait until that date, within the cap."""
    assert _first_delay(header, 0.0) == expected


def test_jitter_spreads_the_clients() -> None:
    """Jobs that failed at the same moment do not retry at the same moment."""
    assert _first_delay("5", 0.5) == 5.5
    assert _first_delay(None, 0.25) == 1.25
    assert 0.0 <= PostOptions().jitter() < 1.0
