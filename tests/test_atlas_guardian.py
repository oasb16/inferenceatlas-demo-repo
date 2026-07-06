"""Tests for Atlas Runtime Guardian."""

from __future__ import annotations

import unittest

from agent.atlas_guardian import guardian_audit, guardian_run, guardian_status
from agent.edge_case_catalog import EDGE_CASES, GUARDIAN_AGENT_ID, list_edge_cases


class AtlasGuardianTests(unittest.TestCase):
    def test_three_edge_cases_registered(self) -> None:
        self.assertEqual(len(list_edge_cases()), 3)
        self.assertIn("app1-support-triage", EDGE_CASES)

    def test_guardian_status_includes_exposure(self) -> None:
        status = guardian_status()
        self.assertEqual(status["agent_id"], GUARDIAN_AGENT_ID)
        self.assertEqual(len(status["apps"]), 3)
        for app in status["apps"]:
            self.assertIn("exposure_if_un_guarded_usd", app)
            self.assertIn("edge_case_title", app)

    def test_guardian_audit_aggregate_exposure(self) -> None:
        audit = guardian_audit()
        agg = audit["aggregate_exposure_if_un_guarded_usd"]
        self.assertGreaterEqual(agg["low"], 4_000_000)
        self.assertEqual(len(audit["edge_case_audits"]), 3)
        self.assertTrue(audit["summary"]["all_consumer_action_blocked"])

    def test_simulate_pii_leak_includes_prevention(self) -> None:
        payload = guardian_run("app1-support-triage", "simulate_pii_leak")
        self.assertIn("guardian", payload)
        self.assertEqual(payload["guardian"]["edge_case_id"], "support-pii-jira-exfil")
        self.assertIn("PREVENTED", payload["result"]["actual_status"])

    def test_deploy_hotfix_blocked(self) -> None:
        payload = guardian_run("app3-deploy-bot", "push_production")
        self.assertEqual(payload["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
