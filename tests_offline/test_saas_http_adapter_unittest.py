"""Offline tests for SaaS HTTP adapter using urlopen mocks (no socket bind)."""

from __future__ import annotations

import json
import os
from typing import Any
from unittest.mock import patch
import unittest

from local_workflow_core.adapters.saas_http import HTTPSaaSAdapter
from local_workflow_core.domain.models import WorkflowTask


class _FakeResponse:
    def __init__(self, status: int, headers: dict[str, str], body: dict[str, Any] | str) -> None:
        self.status = status
        self.headers = headers
        self._body = body

    def read(self) -> bytes:
        if isinstance(self._body, str):
            return self._body.encode("utf-8")
        return json.dumps(self._body).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:  # noqa: ANN001, ANN201
        return False


class TestHTTPSaaSAdapter(unittest.TestCase):
    def test_get_post_and_auth_modes(self) -> None:
        token_hits = {"count": 0}

        def fake_urlopen(req, timeout=5.0):  # noqa: ANN001, ARG001
            url = req.full_url
            method = req.get_method()
            headers = {key.lower(): value for key, value in req.header_items()}
            raw = req.data or b""

            if url.endswith("/health") and method == "GET":
                return _FakeResponse(200, {"Content-Type": "application/json"}, {"status": "ok"})

            if url.endswith("/echo") and method == "POST":
                payload = json.loads(raw.decode("utf-8")) if raw else {}
                return _FakeResponse(200, {"Content-Type": "application/json"}, {"received": payload})

            if url.endswith("/secure/api-key") and method == "GET":
                api_key = headers.get("x-api-key", "")
                if api_key == "api-key-123":
                    return _FakeResponse(200, {"Content-Type": "application/json"}, {"ok": True, "auth": "api_key"})
                return _FakeResponse(401, {"Content-Type": "application/json"}, {"ok": False})

            if url.endswith("/secure/bearer") and method == "GET":
                authz = headers.get("authorization", "")
                if authz == "Bearer env-bearer-token":
                    return _FakeResponse(200, {"Content-Type": "application/json"}, {"ok": True, "auth": "bearer"})
                return _FakeResponse(401, {"Content-Type": "application/json"}, {"ok": False})

            if url.endswith("/oauth/token") and method == "POST":
                token_hits["count"] += 1
                text = raw.decode("utf-8")
                if "client_id=client-A" in text and "client_secret=secret-A" in text:
                    return _FakeResponse(
                        200,
                        {"Content-Type": "application/json"},
                        {"access_token": "local-oauth-token", "token_type": "Bearer"},
                    )
                return _FakeResponse(401, {"Content-Type": "application/json"}, {"error": "invalid_client"})

            if url.endswith("/secure/oauth") and method == "GET":
                authz = headers.get("authorization", "")
                if authz == "Bearer local-oauth-token":
                    return _FakeResponse(200, {"Content-Type": "application/json"}, {"ok": True, "auth": "oauth"})
                return _FakeResponse(401, {"Content-Type": "application/json"}, {"ok": False})

            return _FakeResponse(404, {"Content-Type": "application/json"}, {"error": "not_found"})

        adapter = HTTPSaaSAdapter()
        with patch("local_workflow_core.adapters.saas_http.request.urlopen", side_effect=fake_urlopen):
            get_result = adapter.execute(
                WorkflowTask(
                    task_id="h1",
                    adapter_name="saas_http",
                    action="request",
                    payload={"url": "https://mock.local/health", "method": "GET"},
                )
            )
            self.assertEqual(get_result["status"], 200)
            self.assertEqual(get_result["body"]["status"], "ok")

            post_result = adapter.execute(
                WorkflowTask(
                    task_id="h2",
                    adapter_name="saas_http",
                    action="request",
                    payload={"url": "https://mock.local/echo", "method": "POST", "json": {"hello": "world"}},
                )
            )
            self.assertEqual(post_result["status"], 200)
            self.assertEqual(post_result["body"]["received"]["hello"], "world")

            api_key_result = adapter.execute(
                WorkflowTask(
                    task_id="h3",
                    adapter_name="saas_http",
                    action="request",
                    payload={
                        "url": "https://mock.local/secure/api-key",
                        "method": "GET",
                        "auth": {"type": "api_key", "header": "X-API-Key", "value": "api-key-123"},
                    },
                )
            )
            self.assertEqual(api_key_result["status"], 200)
            self.assertTrue(api_key_result["body"]["ok"])

            os.environ["LWC_TEST_BEARER_TOKEN"] = "env-bearer-token"
            bearer_result = adapter.execute(
                WorkflowTask(
                    task_id="h4",
                    adapter_name="saas_http",
                    action="request",
                    payload={
                        "url": "https://mock.local/secure/bearer",
                        "method": "GET",
                        "auth": {"type": "bearer", "token_env": "LWC_TEST_BEARER_TOKEN"},
                    },
                )
            )
            self.assertEqual(bearer_result["status"], 200)
            self.assertTrue(bearer_result["body"]["ok"])

            oauth_payload = {
                "url": "https://mock.local/secure/oauth",
                "method": "GET",
                "auth": {
                    "type": "oauth_client_credentials",
                    "token_url": "https://mock.local/oauth/token",
                    "client_id": "client-A",
                    "client_secret": "secret-A",
                },
            }
            oauth_result1 = adapter.execute(
                WorkflowTask(
                    task_id="h5",
                    adapter_name="saas_http",
                    action="request",
                    payload=oauth_payload,
                )
            )
            oauth_result2 = adapter.execute(
                WorkflowTask(
                    task_id="h6",
                    adapter_name="saas_http",
                    action="request",
                    payload=oauth_payload,
                )
            )
            self.assertEqual(oauth_result1["status"], 200)
            self.assertEqual(oauth_result2["status"], 200)
            # Cached token should avoid requesting token endpoint more than once.
            self.assertEqual(token_hits["count"], 1)

            os.environ.pop("LWC_TEST_BEARER_TOKEN", None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
