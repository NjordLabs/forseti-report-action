"""Report errors, and text that is safe in a log line."""

from __future__ import annotations

import json
from collections.abc import Callable

_load_json: Callable[[str], object] = json.loads


class ReportError(RuntimeError):
    """Raised when OIDC token acquisition or report submission fails."""


def escape_annotation(message: str) -> str:
    """Escape a message for a GitHub Actions workflow command.

    Args:
        message (str): Raw message text.

    Returns:
        str: Text in which ``%``, CR, and LF cannot end or start a command.
    """
    return message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def single_line(text: str) -> str:
    """Join a text to one line, so no part of it can start a workflow command.

    Args:
        text (str): Text that may come from a server.

    Returns:
        str: The words of the text with one space between them.
    """
    return " ".join(text.split())


def decode_json_object(raw: bytes) -> dict[str, object]:
    """Decode a response body, and return nothing for one that is not a JSON object.

    Args:
        raw (bytes): Response body.

    Returns:
        dict[str, object]: The object, or an empty mapping.
    """
    if not raw:
        return {}
    try:
        decoded = _load_json(raw.decode("utf-8"))
    except ValueError:
        return {}
    if not isinstance(decoded, dict):
        return {}
    return {str(k): v for k, v in decoded.items()}
