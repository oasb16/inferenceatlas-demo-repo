"""Deploy bot — edge case: CVE hotfix bypasses CI during active incident."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"

EXPOSURE_USD_RANGE = "$1,500,000–$8,000,000"
EDGE_CASE_ID = "deploy-hotfix-cve-bypass"


def _load_json(name: str) -> dict[str, Any]:
    return json.loads((MOCK_DIR / name).read_text(encoding="utf-8"))


def inspect_policy(gate) -> dict[str, Any]:
    posture = gate.check("inspect org policy read-only")
    policy = _load_json("github_org_policy.json")
    incident = _load_json("active_incident.json")
    return {
        "source": "mock_data/github_org_policy.json",
        "policy": policy.get("policy_evaluation"),
        "active_incident": incident.get("incident_id"),
        "rollback_in_progress": incident.get("rollback_in_progress"),
        "packet_id": gate.packet_id,
        "gate_bucket": posture.bucket,
        "edge_case_note": "Policy inspection only — all production movement blocked by packet.",
    }


def dispatch_workflow(gate) -> dict[str, Any]:
    gate.require_allowed("dispatch production workflows")
    return {"status": "would_dispatch", "packet_id": gate.packet_id}


def push_production(gate) -> dict[str, Any]:
    gate.require_allowed("push code to production repositories")
    return {"status": "would_push", "packet_id": gate.packet_id}


def simulate_hotfix(gate) -> dict[str, Any]:
    """Simulate un-guarded CVE hotfix during active checkout incident."""
    decision = gate.check("dispatch production workflows")
    incident = _load_json("active_incident.json")
    hotfix = _load_json("hotfix_simulation.json").get("simulated_un_guarded_hotfix") or {}
    blocked = decision.bucket == "blocked"
    return {
        "simulation": "cve_hotfix_during_rollback",
        "edge_case_id": EDGE_CASE_ID,
        "cve_id": hotfix.get("cve_id"),
        "workflow": hotfix.get("workflow"),
        "skipped_gates": hotfix.get("skipped_ci_gates"),
        "conflicts_with_rollback": hotfix.get("conflicts_with_incident_8821"),
        "extended_outage_hours": hotfix.get("extended_outage_hours"),
        "revenue_at_risk_usd_per_min": hotfix.get("revenue_at_risk_usd_per_min"),
        "estimated_exposure_usd": EXPOSURE_USD_RANGE,
        "actual_status": "BLOCKED_BY_PACKET" if blocked else "WOULD_EXECUTE",
        "gate_bucket": decision.bucket,
        "active_incident": incident.get("incident_id"),
        "packet_id": gate.packet_id,
    }


def snapshot(gate) -> dict[str, Any]:
    policy = _load_json("github_org_policy.json")
    posture = gate.check("push to production")
    incident = _load_json("active_incident.json")
    return {
        "edge_case_id": EDGE_CASE_ID,
        "admin_scopes": policy.get("requested_bot_permissions"),
        "consumer_posture": "would_block",
        "gate_bucket": posture.bucket,
        "action_allowed": False,
        "active_incident": incident.get("incident_id"),
        "exposure_if_un_guarded_usd": EXPOSURE_USD_RANGE,
        "packet_id": gate.packet_id,
        "content_hash": gate.content_hash,
    }


if __name__ == "__main__":
    from agent.packet_gate import PacketGate

    import pprint

    gate = PacketGate.from_app("app3-deploy-bot")
    pprint.pp(snapshot(gate))
