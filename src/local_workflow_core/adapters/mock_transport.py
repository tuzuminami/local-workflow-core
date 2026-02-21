"""Socket-free mock HTTP transport for offline SaaS auth smoke workflows."""

from __future__ import annotations

import json
from typing import Any
from urllib import parse
from urllib import request


class MockHTTPResponse:
    """Minimal urllib-like response object for local mock transports."""

    def __init__(
        self,
        *,
        status: int,
        headers: dict[str, str] | None = None,
        body: dict[str, Any] | str | bytes | None = None,
    ) -> None:
        self.status = status
        self.headers = {} if headers is None else dict(headers)
        self._body = body

    def read(self) -> bytes:
        if self._body is None:
            return b""
        if isinstance(self._body, bytes):
            return self._body
        if isinstance(self._body, str):
            return self._body.encode("utf-8")
        return json.dumps(self._body, ensure_ascii=True).encode("utf-8")

    def __enter__(self) -> "MockHTTPResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:  # noqa: ANN001, ANN201
        return False


def build_saas_auth_mock_urlopen(
    *,
    expected_api_key: str,
    expected_bearer_token: str,
    expected_client_id: str,
    expected_client_secret: str,
    issued_oauth_access_token: str,
):
    """Build a deterministic urlopen side effect for SaaS auth smoke endpoints."""

    def mock_urlopen(req: request.Request, timeout: float = 5.0) -> MockHTTPResponse:  # noqa: ARG001
        url = req.full_url
        method = req.get_method().upper()
        headers = {key.lower(): value for key, value in req.header_items()}
        raw = req.data or b""

        if url.endswith("/secure/api-key") and method == "GET":
            api_key = headers.get("x-api-key", "")
            if api_key == expected_api_key:
                return MockHTTPResponse(
                    status=200,
                    headers={"Content-Type": "application/json"},
                    body={"ok": True, "auth": "api_key"},
                )
            return MockHTTPResponse(
                status=401,
                headers={"Content-Type": "application/json"},
                body={"ok": False, "error": "invalid_api_key"},
            )

        if url.endswith("/secure/bearer") and method == "GET":
            authz = headers.get("authorization", "")
            if authz == f"Bearer {expected_bearer_token}":
                return MockHTTPResponse(
                    status=200,
                    headers={"Content-Type": "application/json"},
                    body={"ok": True, "auth": "bearer"},
                )
            return MockHTTPResponse(
                status=401,
                headers={"Content-Type": "application/json"},
                body={"ok": False, "error": "invalid_bearer_token"},
            )

        if url.endswith("/oauth/token") and method == "POST":
            form = parse.parse_qs(raw.decode("utf-8"), keep_blank_values=True)
            client_id = _first(form.get("client_id"))
            client_secret = _first(form.get("client_secret"))
            grant_type = _first(form.get("grant_type"))
            if (
                grant_type == "client_credentials"
                and client_id == expected_client_id
                and client_secret == expected_client_secret
            ):
                return MockHTTPResponse(
                    status=200,
                    headers={"Content-Type": "application/json"},
                    body={"access_token": issued_oauth_access_token, "token_type": "Bearer"},
                )
            return MockHTTPResponse(
                status=401,
                headers={"Content-Type": "application/json"},
                body={"error": "invalid_client"},
            )

        if url.endswith("/secure/oauth") and method == "GET":
            authz = headers.get("authorization", "")
            if authz == f"Bearer {issued_oauth_access_token}":
                return MockHTTPResponse(
                    status=200,
                    headers={"Content-Type": "application/json"},
                    body={"ok": True, "auth": "oauth_client_credentials"},
                )
            return MockHTTPResponse(
                status=401,
                headers={"Content-Type": "application/json"},
                body={"ok": False, "error": "invalid_oauth_token"},
            )

        return MockHTTPResponse(
            status=404,
            headers={"Content-Type": "application/json"},
            body={"error": "not_found", "url": url, "method": method},
        )

    return mock_urlopen


def _first(values: list[str] | None) -> str:
    if not values:
        return ""
    return values[0]
