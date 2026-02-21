"""HTTP adapter to emulate SaaS API connectivity."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib import parse
from urllib import request

from local_workflow_core.domain.models import WorkflowTask


class HTTPSaaSAdapter:
    """SaaS adapter using urllib from the standard library."""

    def __init__(self) -> None:
        self._oauth_token_cache: dict[tuple[str, str, str, str], str] = {}

    def execute(self, task: WorkflowTask) -> dict[str, Any]:
        if task.action != "request":
            raise ValueError(f"unsupported saas_http action: {task.action}")
        return self._request(task.payload)

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = str(payload.get("url", ""))
        method = str(payload.get("method", "GET")).upper()
        headers = dict(payload.get("headers", {}))
        timeout = float(payload.get("timeout_sec", 5.0))
        if not url:
            raise ValueError("url is required")
        auth = payload.get("auth")
        if auth is not None:
            headers.update(self._build_auth_headers(auth=auth, timeout=timeout))

        data_bytes: bytes | None = None
        if "json" in payload:
            data_bytes = json.dumps(payload["json"]).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        elif "body" in payload:
            body = payload["body"]
            if isinstance(body, str):
                data_bytes = body.encode("utf-8")
            elif isinstance(body, bytes):
                data_bytes = body
            else:
                raise TypeError("body must be str or bytes")

        req = request.Request(url=url, method=method, headers=headers, data=data_bytes)
        with request.urlopen(req, timeout=timeout) as resp:  # nosec B310 (internal/local usage)
            raw = resp.read()
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            else:
                body = raw.decode("utf-8")
            return {
                "status": resp.status,
                "headers": dict(resp.headers.items()),
                "body": body,
            }

    def _build_auth_headers(self, auth: dict[str, Any], timeout: float) -> dict[str, str]:
        if not isinstance(auth, dict):
            raise TypeError("auth must be a dict")
        auth_type = str(auth.get("type", "")).strip()
        if not auth_type:
            raise ValueError("auth.type is required")

        if auth_type == "api_key":
            header = str(auth.get("header", "X-API-Key"))
            value = _resolve_secret(auth, value_key="value", env_key="value_env")
            return {header: value}

        if auth_type == "bearer":
            token = _resolve_secret(auth, value_key="token", env_key="token_env")
            scheme = str(auth.get("scheme", "Bearer"))
            return {"Authorization": f"{scheme} {token}"}

        if auth_type == "oauth_client_credentials":
            token = self._oauth_client_credentials_token(auth=auth, timeout=timeout)
            scheme = str(auth.get("scheme", "Bearer"))
            return {"Authorization": f"{scheme} {token}"}

        raise ValueError(f"unsupported auth.type: {auth_type}")

    def _oauth_client_credentials_token(self, auth: dict[str, Any], timeout: float) -> str:
        token_url = str(auth.get("token_url", ""))
        client_id = _resolve_secret(auth, value_key="client_id", env_key="client_id_env")
        client_secret = _resolve_secret(auth, value_key="client_secret", env_key="client_secret_env")
        scope = str(auth.get("scope", ""))
        audience = str(auth.get("audience", ""))
        force_refresh = bool(auth.get("force_refresh", False))

        if not token_url:
            raise ValueError("oauth token_url is required")

        cache_key = (token_url, client_id, scope, audience)
        if not force_refresh and cache_key in self._oauth_token_cache:
            return self._oauth_token_cache[cache_key]

        form: dict[str, str] = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if scope:
            form["scope"] = scope
        if audience:
            form["audience"] = audience

        data = parse.urlencode(form).encode("utf-8")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        headers.update(dict(auth.get("token_headers", {})))
        req = request.Request(url=token_url, method="POST", headers=headers, data=data)
        with request.urlopen(req, timeout=timeout) as resp:  # nosec B310 (internal/local usage)
            raw = resp.read()
            token_payload = json.loads(raw.decode("utf-8")) if raw else {}
        token_field = str(auth.get("token_field", "access_token"))
        token = str(token_payload.get(token_field, ""))
        if not token:
            raise ValueError(f"token response missing field: {token_field}")
        self._oauth_token_cache[cache_key] = token
        return token


def _resolve_secret(auth: dict[str, Any], *, value_key: str, env_key: str) -> str:
    if value_key in auth and auth[value_key] not in (None, ""):
        return str(auth[value_key])
    if env_key in auth and auth[env_key]:
        env_name = str(auth[env_key])
        env_value = os.getenv(env_name, "")
        if env_value:
            return env_value
        raise ValueError(f"environment variable is empty: {env_name}")
    raise ValueError(f"missing auth secret: {value_key} or {env_key}")
