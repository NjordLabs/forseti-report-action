"""Reading of the ``Retry-After`` header."""

from __future__ import annotations

from datetime import UTC
from email.utils import parsedate_to_datetime


def retry_after_seconds(header: str, now: float) -> float | None:
    """Return the wait that a ``Retry-After`` header asks for.

    Args:
        header (str): Header value: seconds or an HTTP date.
        now (float): Current time as a POSIX timestamp.

    Returns:
        float | None: Seconds to wait, or ``None`` when the value is not valid.
    """
    value = header.strip()
    if value.isascii() and value.isdigit():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max(moment.timestamp() - now, 0.0)
