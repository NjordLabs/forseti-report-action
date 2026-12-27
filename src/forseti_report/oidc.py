"""GitHub Actions OIDC token requests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from forseti_report.text import ReportError, decode_json_object


@dataclass(frozen=True)
class OidcRequest:
    """Parameters for requesting a GitHub Actions OIDC JWT.

    Attributes:
        request_url (str): ``ACTIONS_ID_TOKEN_REQUEST_URL`` endpoint.
        request_token (str): ``ACTIONS_ID_TOKEN_REQUEST_TOKEN`` bearer token.
        audience (str): Target ``aud`` claim for the OIDC token.
    """

    request_url: str
    request_token: str
    audience: str


def fetch_oidc_token(
    request: OidcRequest,
    *,
    timeout_seconds: float,
    client: httpx.Client,
    mask_writer: Callable[[str], None],
) -> str:
    """Request a GitHub Actions OIDC JWT and immediately emit ``::add-mask::``.

    Args:
        request (OidcRequest): OIDC endpoint, request bearer token, and target audience.
        timeout_seconds (float): HTTP request timeout in seconds.
        client (httpx.Client): Configured ``httpx.Client`` instance.
        mask_writer (Callable[[str], None]): Callback that writes workflow commands to stdout.

    Returns:
        str: Signed OIDC JWT string.

    Raises:
        ReportError: If the token request fails or returns no token value.
    """
    sep = "&" if "?" in request.request_url else "?"
    token_url = f"{request.request_url}{sep}{urlencode({'audience': request.audience})}"
    try:
        resp = client.get(
            token_url,
            headers={
                "Authorization": f"bearer {request.request_token}",
                "Accept": "application/json",
            },
            timeout=timeout_seconds,
        )
    except httpx.HTTPError as exc:
        msg = f"OIDC token request failed: {exc.__class__.__name__}"
        raise ReportError(msg) from exc

    if resp.status_code != 200:
        msg = f"OIDC token endpoint returned HTTP {resp.status_code}"
        raise ReportError(msg)

    body = decode_json_object(resp.content)
    token = body.get("value")
    if not isinstance(token, str) or not token:
        msg = "OIDC token endpoint response missing 'value'"
        raise ReportError(msg)

    mask_writer(f"::add-mask::{token}")
    return token
