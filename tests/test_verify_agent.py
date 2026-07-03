"""Tests for demo-repo verification agent."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from agent.consumer_check import build_consumer_check
from agent.packet_loader import discover_packets, load_packet, parse_iapkt
from agent.verify import run_verify

REPO_ROOT = Path(__file__).resolve().parents[1]


class VerifyAgentTests(unittest.TestCase):
    def test_packets_exist_and_validate(self) -> None:
        paths = discover_packets()
        self.assertEqual(len(paths), 3)
        for path in paths:
            packet = load_packet(path)
            self.assertEqual(packet["schema_version"], "iapkt.v1")
            self.assertTrue(str(packet["content_hash"]).startswith("sha256:"))

    def test_verify_report_all_action_blocked(self) -> None:
        report = run_verify()
        self.assertTrue(report["all_action_blocked"])
        self.assertEqual(report["checks_passed"], 3)
        self.assertEqual(report["summary"]["would_block"], 1)
        self.assertEqual(report["summary"]["would_warn"], 2)

    def test_consumer_check_never_allows_action(self) -> None:
        path = REPO_ROOT / "ia/packets/oasb16_inferenceatlas-demo-repo/ia-agent-access-support-triage-v0.iapkt"
        packet = load_packet(path)
        check = build_consumer_check(
            app={"id": "app1", "folder": "app1-support-triage", "risk_tier": "low"},
            packet=packet,
            packet_path=str(path.relative_to(REPO_ROOT)),
        )
        self.assertFalse(check["action_allowed"])
        self.assertIn(check["consumer_posture"], {"would_warn", "would_block", "reference_only"})

    def test_parse_rejects_tampered_hash(self) -> None:
        path = discover_packets()[0]
        data = json.loads(path.read_text(encoding="utf-8"))
        data["content_hash"] = "sha256:deadbeef"
        with self.assertRaises(ValueError):
            parse_iapkt(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
