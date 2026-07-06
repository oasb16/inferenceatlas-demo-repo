"""Tests for the real access_request.yml → iapkt → packet gate pipeline."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from agent.access_request_loader import load_app_access_request
from agent.ia_demo_bridge import import_agent_demo
from agent.packet_builder import AppPacketConfig, build_app_packet
from agent.packet_gate import PacketGate, PacketGateError
from agent.packet_loader import discover_packets, load_packet
from agent.run_app import run_app_action

REPO_ROOT = Path(__file__).resolve().parents[1]


class PacketPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mods = import_agent_demo()

    def test_access_request_loader_reads_yaml(self) -> None:
        doc, access_request, raw_text = load_app_access_request("app1-support-triage")
        self.assertEqual(doc["app_id"], "app1-support-triage")
        self.assertIn("read issues", raw_text)
        self.assertGreater(len(access_request.requested_tools), 0)

    def test_build_app_packet_has_real_pipeline_fields(self) -> None:
        cfg = AppPacketConfig(
            app_id="app1-support-triage",
            folder="app1-support-triage",
            packet_id="ia-agent-access-support-triage-v0",
            run_id="ia-demo-run-app1-support-triage",
        )
        result = build_app_packet(cfg, mods=self.mods)
        iapkt = result["iapkt"]
        self.assertEqual(iapkt["schema_version"], "iapkt.v1")
        self.assertIn("decision", iapkt["packet_body"])
        self.assertIn("approval_posture", iapkt["packet_body"])
        self.assertTrue(iapkt["movement_classes"]["allowed"])
        self.assertEqual(result["review_run"]["stage"], "packet_generated")

    def test_packet_gate_blocks_admin_deploy_bot(self) -> None:
        path = REPO_ROOT / "ia/packets/oasb16_inferenceatlas-demo-repo/ia-agent-access-admin-code-fix-v0.iapkt"
        packet = load_packet(path)
        gate = PacketGate(packet)
        self.assertEqual(gate.classify("push to production"), "blocked")
        with self.assertRaises(PacketGateError):
            gate.require_allowed("push code to production repositories")

    def test_run_app_read_issues_executes_for_app1(self) -> None:
        payload = run_app_action("app1-support-triage", "read_issues")
        self.assertEqual(payload["status"], "executed")
        self.assertEqual(payload["gate"]["bucket"], "allowed")

    def test_run_app_draft_jira_requires_review(self) -> None:
        payload = run_app_action("app1-support-triage", "draft_jira")
        self.assertEqual(payload["status"], "review_required")
        self.assertEqual(payload["gate"]["bucket"], "review_required")

    def test_run_app_push_production_blocked_for_app3(self) -> None:
        payload = run_app_action("app3-deploy-bot", "push_production")
        self.assertEqual(payload["status"], "blocked")

    def test_committed_packets_validate(self) -> None:
        self.assertEqual(len(discover_packets()), 3)
        for path in discover_packets():
            packet = load_packet(path)
            self.assertTrue(str(packet["content_hash"]).startswith("sha256:"))
            trail = packet.get("audit_trail") or []
            events = {item.get("event") for item in trail if isinstance(item, dict)}
            self.assertTrue(events & {"demo_repo_packet_built", "packet_materialized"})


if __name__ == "__main__":
    unittest.main()
