from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from scripts.operator_stage_api import handle_request, handle_rollback_request


class TestOperatorStageApi(TestCase):
    def test_handle_request_success(self):
        payload = {
            "workflow": "configs/workflows/order_intake_workflow.json",
            "stage": "shadow",
            "canary_percent": 10,
            "audit_dir": "data",
        }
        summary = {"stage": "shadow", "workflow": payload["workflow"], "steps": []}
        with patch("scripts.operator_stage_api.run_stage", return_value=(summary, True)):
            status, response = handle_request(payload)
        self.assertEqual(status, 200)
        self.assertEqual(response["summary"], summary)
        self.assertTrue(response["success"])
        self.assertIn("session", response)

    def test_handle_request_failure(self):
        payload = {
            "workflow": "configs/workflows/order_intake_workflow.json",
            "stage": "canary",
        }
        summary = {"stage": "canary", "workflow": payload["workflow"], "steps": []}
        with patch("scripts.operator_stage_api.run_stage", return_value=(summary, False)):
            status, response = handle_request(payload)
        self.assertEqual(status, 500)
        self.assertFalse(response["success"])
        self.assertIn("session", response)

    def test_handle_request_missing_field(self):
        payload = {"workflow": "configs/workflows/order_intake_workflow.json"}
        with self.assertRaises(ValueError) as ctx:
            handle_request(payload)
        self.assertIn("missing fields", str(ctx.exception))

    def test_handle_rollback_request_success(self):
        payload = {
            "workflow": "configs/workflows/order_intake_workflow.json",
            "target_stage": "canary",
        }
        summary = {"stage": "rollback-canary", "workflow": payload["workflow"], "steps": []}
        with patch("scripts.operator_stage_api.run_rollback", return_value=(summary, True)):
            status, response = handle_rollback_request(payload)
        self.assertEqual(status, 200)
        self.assertTrue(response["success"])
        self.assertEqual(response["summary"], summary)
        self.assertIn("session", response)

    def test_handle_rollback_request_missing_field(self):
        payload = {"target_stage": "canary"}
        with self.assertRaises(ValueError) as ctx:
            handle_rollback_request(payload)
        self.assertIn("missing fields", str(ctx.exception))

