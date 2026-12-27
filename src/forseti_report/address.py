"""Address of the tracker: ingest endpoint and token audience."""

from __future__ import annotations

from urllib.parse import SplitResult, urlsplit, urlunsplit

from forseti_report.text import ReportError

_INGEST_PATH = "/api/v1/reports"
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _split_url(url: str) -> SplitResult:
    """Split a tracker URL, and refuse one that would send a token without TLS."""
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        msg = f"invalid Forseti URL: {url!r}"
        raise ReportError(msg)
    if parsed.scheme == "http" and parsed.hostname not in _LOOPBACK_HOSTS:
        msg = "the Forseti URL must use https (http is only for localhost, 127.0.0.1 and ::1)"
        raise ReportError(msg)
    return parsed


def normalize_ingest_url(url: str) -> str:
    """Normalize a base or endpoint URL to the Forseti ingest route.

    Args:
        url (str): Base Forseti URL or full ``/api/v1/reports`` URL.

    Returns:
        str: Normalized ingest endpoint URL.
    """
    parsed = _split_url(url)
    path = parsed.path.rstrip("/")
    if not path.endswith(_INGEST_PATH):
        path = f"{path}{_INGEST_PATH}"
    return urlunsplit(parsed._replace(path=path))


def url_origin(url: str) -> str:
    """Return ``scheme://host[:port]``, the default OIDC audience.

    Args:
        url (str): Base Forseti URL or full ``/api/v1/reports`` URL.

    Returns:
        str: Origin in lower case, without credentials, path, or query.
    """
    parsed = _split_url(url)
    host = parsed.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    port = "" if parsed.port is None else f":{parsed.port}"
    return f"{parsed.scheme}://{host}{port}"
