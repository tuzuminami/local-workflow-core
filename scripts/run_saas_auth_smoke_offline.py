"""Run the SaaS auth smoke workflow fully offline without socket binding."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from local_workflow_core.adapters.mock_transport import build_saas_auth_mock_urlopen
from local_workflow_core.domain.models import WorkflowResult
from local_workflow_core.runtime.bootstrap import build_tasks
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine
from local_workflow_core.runtime.bootstrap import load_workflow_definition


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKFLOW = REPO_ROOT / "configs" / "workflows" / "saas_auth_smoke_workflow.json"
DEFAULT_AUDIT_PATH = REPO_ROOT / "data" / "saas-auth-smoke-offline-audit.jsonl"

API_KEY_ENV = "LWC_SAAS_API_KEY"
BEARER_TOKEN_ENV = "LWC_SAAS_BEARER_TOKEN"
OAUTH_CLIENT_ID_ENV = "LWC_SAAS_OAUTH_CLIENT_ID"
OAUTH_CLIENT_SECRET_ENV = "LWC_SAAS_OAUTH_CLIENT_SECRET"
OAUTH_ACCESS_TOKEN_ENV = "LWC_SAAS_OAUTH_ACCESS_TOKEN"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workflow", default=str(DEFAULT_WORKFLOW), help="Path to workflow definition JSON")
    parser.add_argument("--actor", default="saas-auth-smoke-offline")
    parser.add_argument("--audit-path", default=str(DEFAULT_AUDIT_PATH))
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    secrets = _ensure_default_auth_envs()
    workflow = load_workflow_definition(args.workflow)
    tasks = build_tasks(workflow["tasks"])
    engine = create_engine(
        rollout_mode="full",
        canary_percent=0,
        audit_path=args.audit_path,
        registry=create_default_registry(),
    )
    mock_urlopen = build_saas_auth_mock_urlopen(
        expected_api_key=secrets[API_KEY_ENV],
        expected_bearer_token=secrets[BEARER_TOKEN_ENV],
        expected_client_id=secrets[OAUTH_CLIENT_ID_ENV],
        expected_client_secret=secrets[OAUTH_CLIENT_SECRET_ENV],
        issued_oauth_access_token=secrets[OAUTH_ACCESS_TOKEN_ENV],
    )
    with patch("local_workflow_core.adapters.saas_http.request.urlopen", side_effect=mock_urlopen):
        results = engine.run(tasks, actor=args.actor)

    output = {
        "workflow": workflow.get("name", Path(args.workflow).name),
        "task_count": len(tasks),
        "result_count": len(results),
        "all_succeeded": all(_is_success(r) for r in results),
        "results": [_to_result_dict(r) for r in results],
        "env_keys": [
            API_KEY_ENV,
            BEARER_TOKEN_ENV,
            OAUTH_CLIENT_ID_ENV,
            OAUTH_CLIENT_SECRET_ENV,
            OAUTH_ACCESS_TOKEN_ENV,
        ],
    }
    if args.pretty:
        print(json.dumps(output, ensure_ascii=True, indent=2, sort_keys=True))
    else:
        print(json.dumps(output, ensure_ascii=True))
    return 0 if output["all_succeeded"] else 1


def _ensure_default_auth_envs() -> dict[str, str]:
    defaults = {
        API_KEY_ENV: "offline-api-key-123",
        BEARER_TOKEN_ENV: "offline-bearer-token-xyz",
        OAUTH_CLIENT_ID_ENV: "offline-client-id",
        OAUTH_CLIENT_SECRET_ENV: "offline-client-secret",
        OAUTH_ACCESS_TOKEN_ENV: "offline-oauth-access-token",
    }
    resolved: dict[str, str] = {}
    for key, fallback in defaults.items():
        value = os.getenv(key)
        if value:
            resolved[key] = value
            continue
        os.environ[key] = fallback
        resolved[key] = fallback
    return resolved


def _is_success(result: WorkflowResult) -> bool:
    if result.status != "succeeded":
        return False
    status_code = _to_status_code(result.output.get("status"))
    if status_code is None:
        return True
    return 200 <= status_code < 300


def _to_status_code(value: object) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_result_dict(result: WorkflowResult) -> dict[str, object]:
    return {
        "run_id": result.run_id,
        "task_id": result.task_id,
        "status": result.status,
        "http_status": _to_status_code(result.output.get("status")),
        "output": result.output,
        "error": result.error,
    }


if __name__ == "__main__":
    sys.exit(main())
