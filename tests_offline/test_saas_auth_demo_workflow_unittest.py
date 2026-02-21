"""Offline tests for SaaS auth smoke workflow template (no network)."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from local_workflow_core.adapters.mock_transport import build_saas_auth_mock_urlopen
from local_workflow_core.runtime.bootstrap import build_tasks
from local_workflow_core.runtime.bootstrap import create_default_registry
from local_workflow_core.runtime.bootstrap import create_engine
from local_workflow_core.runtime.bootstrap import load_workflow_definition


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestSaaSAuthSmokeWorkflowOffline(unittest.TestCase):
    def test_saas_auth_smoke_workflow_uses_all_auth_modes_offline(self) -> None:
        workflow_path = REPO_ROOT / "configs" / "workflows" / "saas_auth_smoke_workflow.json"
        workflow = load_workflow_definition(workflow_path)
        tasks = build_tasks(workflow["tasks"])
        env = {
            "LWC_SAAS_API_KEY": "offline-api-key-123",
            "LWC_SAAS_BEARER_TOKEN": "offline-bearer-token-xyz",
            "LWC_SAAS_OAUTH_CLIENT_ID": "offline-client-id",
            "LWC_SAAS_OAUTH_CLIENT_SECRET": "offline-client-secret",
            "LWC_SAAS_OAUTH_ACCESS_TOKEN": "offline-oauth-access-token",
        }
        backup = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        mock_urlopen = build_saas_auth_mock_urlopen(
            expected_api_key=env["LWC_SAAS_API_KEY"],
            expected_bearer_token=env["LWC_SAAS_BEARER_TOKEN"],
            expected_client_id=env["LWC_SAAS_OAUTH_CLIENT_ID"],
            expected_client_secret=env["LWC_SAAS_OAUTH_CLIENT_SECRET"],
            issued_oauth_access_token=env["LWC_SAAS_OAUTH_ACCESS_TOKEN"],
        )
        try:
            with TemporaryDirectory() as td:
                engine = create_engine(
                    rollout_mode="full",
                    canary_percent=0,
                    audit_path=Path(td) / "audit.jsonl",
                    registry=create_default_registry(),
                )
                with patch(
                    "local_workflow_core.adapters.saas_http.request.urlopen",
                    side_effect=mock_urlopen,
                ):
                    results = engine.run(tasks, actor="offline-test")
        finally:
            for key, value in backup.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.assertEqual(len(results), 3)
        for result in results:
            self.assertEqual(result.status, "succeeded")
            self.assertEqual(result.output["status"], 200)
        by_task = {result.task_id: result.output["body"]["auth"] for result in results}
        self.assertEqual(by_task["saas_health_with_api_key"], "api_key")
        self.assertEqual(by_task["saas_health_with_bearer_env"], "bearer")
        self.assertEqual(
            by_task["saas_health_with_oauth_client_credentials"],
            "oauth_client_credentials",
        )

    def test_saas_auth_smoke_workflow_fails_without_api_key_env(self) -> None:
        workflow_path = REPO_ROOT / "configs" / "workflows" / "saas_auth_smoke_workflow.json"
        workflow = load_workflow_definition(workflow_path)
        tasks = build_tasks(workflow["tasks"])
        env = {
            "LWC_SAAS_BEARER_TOKEN": "offline-bearer-token-xyz",
            "LWC_SAAS_OAUTH_CLIENT_ID": "offline-client-id",
            "LWC_SAAS_OAUTH_CLIENT_SECRET": "offline-client-secret",
            "LWC_SAAS_OAUTH_ACCESS_TOKEN": "offline-oauth-access-token",
        }
        backup = {
            "LWC_SAAS_API_KEY": os.environ.get("LWC_SAAS_API_KEY"),
            "LWC_SAAS_BEARER_TOKEN": os.environ.get("LWC_SAAS_BEARER_TOKEN"),
            "LWC_SAAS_OAUTH_CLIENT_ID": os.environ.get("LWC_SAAS_OAUTH_CLIENT_ID"),
            "LWC_SAAS_OAUTH_CLIENT_SECRET": os.environ.get("LWC_SAAS_OAUTH_CLIENT_SECRET"),
            "LWC_SAAS_OAUTH_ACCESS_TOKEN": os.environ.get("LWC_SAAS_OAUTH_ACCESS_TOKEN"),
        }
        os.environ.pop("LWC_SAAS_API_KEY", None)
        os.environ.update(env)
        mock_urlopen = build_saas_auth_mock_urlopen(
            expected_api_key="unused-api-key",
            expected_bearer_token=env["LWC_SAAS_BEARER_TOKEN"],
            expected_client_id=env["LWC_SAAS_OAUTH_CLIENT_ID"],
            expected_client_secret=env["LWC_SAAS_OAUTH_CLIENT_SECRET"],
            issued_oauth_access_token=env["LWC_SAAS_OAUTH_ACCESS_TOKEN"],
        )
        try:
            with TemporaryDirectory() as td:
                engine = create_engine(
                    rollout_mode="full",
                    canary_percent=0,
                    audit_path=Path(td) / "audit.jsonl",
                    registry=create_default_registry(),
                )
                with patch(
                    "local_workflow_core.adapters.saas_http.request.urlopen",
                    side_effect=mock_urlopen,
                ):
                    results = engine.run(tasks, actor="offline-test")
        finally:
            for key, value in backup.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.assertEqual(len(results), 3)
        by_task = {result.task_id: result for result in results}
        self.assertEqual(by_task["saas_health_with_api_key"].status, "failed")
        self.assertIn(
            "environment variable is empty: LWC_SAAS_API_KEY",
            by_task["saas_health_with_api_key"].error,
        )
        self.assertEqual(by_task["saas_health_with_bearer_env"].status, "succeeded")
        self.assertEqual(by_task["saas_health_with_oauth_client_credentials"].status, "succeeded")


if __name__ == "__main__":
    unittest.main(verbosity=2)
