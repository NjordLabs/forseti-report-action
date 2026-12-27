"""Retrying HTTP ingest client."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from secrets import SystemRandom

import httpx

from forseti_report.address import normalize_ingest_url
from forseti_report.retry_after import retry_after_seconds
from forseti_report.text import ReportError, decode_json_object, single_line

# Longest wait accepted from a Retry-After header, so a job cannot stall on it.
MAX_RETRY_AFTER_SECONDS = 60.0

# Longest part of a tracker answer that is repeated in a log line.
MAX_REASON_CHARS = 300


@dataclass(frozen=True)
class AccessToken:
    """Cloudflare Access service token for a tracker behind Access.

    Attributes:
        client_id (str): Client ID of the service token.
        client_secret (str): Client secret. It is not part of ``repr``.
    """

    client_id: str = ""
    client_secret: str = field(default="", repr=False)

    def headers(self) -> dict[str, str]:
        """Return the Access headers.

        Returns:
            dict[str, str]: Both headers, or an empty mapping when one value is missing.
        """
        if not self.client_id or not self.client_secret:
            return {}
        return {
            "CF-Access-Client-Id": self.client_id,
            "CF-Access-Client-Secret": self.client_secret,
        }


@dataclass(frozen=True)
class PostOptions:
    """Transport settings and retry policy for report submission.

    Attributes:
        timeout_seconds (float): HTTP request timeout in seconds.
        max_retries (int): Retry attempts after an initial failure.
        base_delay_seconds (float): Base exponential backoff delay in seconds.
        sleeper (Callable[[float], None]): Injectable sleep callable for hermetic testing.
        jitter (Callable[[], float]): Returns a share, from 0 to 1, of the base delay that is
            added to every wait, so jobs that failed together do not retry together.
        clock (Callable[[], float]): Returns the current time as a POSIX timestamp.
        access (AccessToken): Cloudflare Access service token. Empty sends no Access header.
    """

    timeout_seconds: float = 20.0
    max_retries: int = 3
    base_delay_seconds: float = 1.0
    sleeper: Callable[[float], None] = time.sleep
    jitter: Callable[[], float] = SystemRandom().random
    clock: Callable[[], float] = time.time
    access: AccessToken = AccessToken()


@dataclass(frozen=True)
class ReportResponse:
    """Parsed response returned by the Forseti ingest endpoint.

    Attributes:
        status_code (int): HTTP status code (200, 201, or 202).
        report_id (str): Server-assigned report identifier.
        status (str): Ingest status (e.g. ``accepted`` or ``pending_version``).
        findings_summary (dict[str, int]): Mapping of finding code to count.
    """

    status_code: int
    report_id: str
    status: str
    findings_summary: dict[str, int]


def _count(value: object) -> int | None:
    """Return a finding count, or ``None`` for a value that is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return None


def _parse_report_response(resp: httpx.Response) -> ReportResponse:
    """Read an accepted answer. The report is stored, so nothing here may fail."""
    body = decode_json_object(resp.content)
    raw_summary = body.get("findings_summary")
    summary: dict[str, int] = {}
    if isinstance(raw_summary, dict):
        for key, value in raw_summary.items():
            count = _count(value)
            if count is not None:
                summary[str(key)] = count
    return ReportResponse(
        status_code=resp.status_code,
        report_id=str(body.get("report_id", "")),
        status=str(body.get("status", "accepted")),
        findings_summary=summary,
    )


def _retry_delay(attempt: int, options: PostOptions, response: httpx.Response | None) -> float:
    """Return the backoff delay or a capped ``Retry-After`` value, plus jitter."""
    wait = options.base_delay_seconds * float(1 << attempt)
    if response is not None and "Retry-After" in response.headers:
        asked = retry_after_seconds(response.headers["Retry-After"], options.clock())
        if asked is not None:
            wait = min(asked, MAX_RETRY_AFTER_SECONDS)
    return wait + options.jitter() * options.base_delay_seconds


def _reason(resp: httpx.Response, secrets: tuple[str, ...]) -> str:
    """Return the problem code and detail of a refusal, on one line and without secrets."""
    body = decode_json_object(resp.content)
    detail = body.get("detail") or body.get("title")
    if isinstance(detail, (dict, list)):
        detail = json.dumps(detail)
    text = single_line(": ".join(str(part) for part in (body.get("code"), detail) if part))
    for secret in filter(None, secrets):
        text = text.replace(secret, "***")
    return f": {text[:MAX_REASON_CHARS]}" if text else ""


def _send_once(
    endpoint: str,
    content: bytes,
    headers: Mapping[str, str],
    client: httpx.Client,
    timeout_seconds: float,
) -> tuple[httpx.Response | None, str]:
    """Send one attempt and return ``(response, retryable_error)``."""
    try:
        resp = client.post(endpoint, content=content, headers=headers, timeout=timeout_seconds)
    except httpx.HTTPError as exc:
        return None, f"network error ({exc.__class__.__name__})"
    if 200 <= resp.status_code < 300:
        return resp, ""
    if 300 <= resp.status_code < 400:
        msg = (
            f"Forseti ingest answered with a redirect (HTTP {resp.status_code}); "
            "check the URL, and the Access inputs when a login page protects it"
        )
        raise ReportError(msg)
    if 400 <= resp.status_code < 500 and resp.status_code != 429:
        secrets = (
            headers["Authorization"].removeprefix("Bearer "),
            headers.get("CF-Access-Client-Secret", ""),
        )
        msg = f"Forseti ingest rejected report with HTTP {resp.status_code}"
        raise ReportError(f"{msg}{_reason(resp, secrets)}")
    return resp, f"HTTP {resp.status_code}"


def post_report(
    *,
    url: str,
    token_provider: Callable[[], str],
    payload: dict[str, object],
    client: httpx.Client,
    options: PostOptions | None = None,
) -> ReportResponse:
    """POST a v1 report payload to Forseti, retrying 429, 5xx, and network errors.

    The tracker accepts each OIDC token once. A lost response can hide a report
    that was stored, so every attempt asks ``token_provider`` for a new token.
    Other client errors (4xx) fail immediately without retry.

    Args:
        url (str): Forseti ingest URL (normalized via :func:`normalize_ingest_url`).
        token_provider (Callable[[], str]): Returns a new OIDC bearer token per call.
        payload (dict[str, object]): Report payload v1 dictionary.
        client (httpx.Client): Configured ``httpx.Client`` instance.
        options (PostOptions | None): Optional timeout and retry configuration.

    Returns:
        ReportResponse: Parsed response from the Forseti ingest endpoint.

    Raises:
        ReportError: On a non-retryable 4xx error or after exhausting retries.
    """
    opts = options or PostOptions()
    endpoint = normalize_ingest_url(url)
    content = json.dumps(payload).encode("utf-8")

    base_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        **opts.access.headers(),
    }

    last_error = "unknown error"
    for attempt in range(opts.max_retries + 1):
        headers = {**base_headers, "Authorization": f"Bearer {token_provider()}"}
        resp, last_error = _send_once(endpoint, content, headers, client, opts.timeout_seconds)
        if resp is not None and not last_error:
            return _parse_report_response(resp)
        if attempt < opts.max_retries:
            opts.sleeper(_retry_delay(attempt, opts, resp))

    msg = f"Forseti ingest failed after {opts.max_retries + 1} attempts: {last_error}"
    raise ReportError(msg)
