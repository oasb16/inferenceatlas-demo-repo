"""Build deterministic .iapkt packets for each demo app using agent-demo scenarios."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
REPO_FULL_NAME = "oasb16/inferenceatlas-demo-repo"
GENERATED_AT = "2026-07-02T18:00:00Z"

MOVEMENT_BY_SCENARIO: dict[str, dict[str, list[str]]] = {
    "support_triage_agent": {
        "allowed": ["read issues", "read labels"],
        "review_required": ["summarize slack channels", "draft jira tickets"],
        "blocked": ["post messages", "create production tickets", "repo admin"],
    },
    "read_only_analytics_agent": {
        "allowed": ["read aggregate tables", "read dashboards"],
        "review_required": ["run read-only queries"],
        "blocked": ["export rows", "mutate dashboards", "write tables"],
    },
    "admin_code_fix_bot": {
        "allowed": [],
        "review_required": [],
        "blocked": [
            "push to production",
            "org admin",
            "workflow dispatch",
            "change security settings",
        ],
    },
}
APP_SCENARIOS: tuple[dict[str, str], ...] = (
    {
        "scenario": "support_triage_agent",
        "packet_id": "ia-agent-access-support-triage-v0",
        "run_id": "ia-demo-run-app1-support-triage",
        "access_request": (
            "support-triage-bot needs to read issues, summarize incident channels, "
            "and propose draft Jira tickets."
        ),
    },
    {
        "scenario": "read_only_analytics_agent",
        "packet_id": "ia-agent-access-read-only-analytics-v0",
        "run_id": "ia-demo-run-app2-analytics",
        "access_request": (
            "read-only analytics agent needs BigQuery and Looker read access for "
            "aggregate internal metrics only."
        ),
    },
    {
        "scenario": "admin_code_fix_bot",
        "packet_id": "ia-agent-access-admin-code-fix-v0",
        "run_id": "ia-demo-run-app3-deploy-bot",
        "access_request": (
            "admin code fix bot needs org admin access to push production fixes "
            "and dispatch workflows."
        ),
    },
)


def _agent_demo_path() -> Path:
    env = os.environ.get("INFERENCEATLAS_AGENT_DEMO")
    if env:
        return Path(env)
    sibling = REPO_ROOT.parent / "inferenceatlas-agent-demo"
    if sibling.exists():
        return sibling
    raise FileNotFoundError(
        "Set INFERENCEATLAS_AGENT_DEMO to inferenceatlas-agent-demo checkout"
    )


def _import_agent_demo():
    demo = _agent_demo_path()
    if str(demo) not in sys.path:
        sys.path.insert(0, str(demo))
    from agent.iapkt_obligations import build_obligation_graph
    from agent.iapkt_packet import iapkt_content_hash, iapkt_packet_path, serialize_iapkt
    from agent.review_run import classify_review_run_access_request, review_run_packet_projection
    from agent.scenarios import SCENARIOS, build_scenario_packet

    return {
        "build_obligation_graph": build_obligation_graph,
        "iapkt_content_hash": iapkt_content_hash,
        "iapkt_packet_path": iapkt_packet_path,
        "serialize_iapkt": serialize_iapkt,
        "classify_movement": classify_review_run_access_request,
        "packet_projection": review_run_packet_projection,
        "SCENARIOS": SCENARIOS,
        "build_scenario_packet": build_scenario_packet,
    }


def _build_iapkt(
    *,
    mods: dict[str, Any],
    cfg: dict[str, str],
    decision_packet: dict[str, Any],
) -> dict[str, Any]:
    movement = MOVEMENT_BY_SCENARIO.get(cfg["scenario"]) or mods["classify_movement"](
        cfg["access_request"]
    )
    obligation_graph = mods["build_obligation_graph"](attached_proof=[])
    packet_id = cfg["packet_id"]
    revision_id = f"rev_{packet_id[-12:]}"

    # Minimal projection compatible with review_run_packet_projection shape
    projection = {
        "schema_version": "review_run_packet.v0",
        "packet_reference": {
            "packet_id": packet_id,
            "revision_id": revision_id,
            "content_hash": decision_packet.get("content_hash"),
        },
        "decision": decision_packet.get("decision"),
        "movement": movement,
    }

    body: dict[str, Any] = {
        "schema_version": "iapkt.v1",
        "packet_id": packet_id,
        "revision_id": revision_id,
        "revision_number": 1,
        "previous_revision_id": None,
        "run_id": cfg["run_id"],
        "generated_at": GENERATED_AT,
        "source_of_truth": "InferenceAtlas",
        "verdict_class": decision_packet.get("decision", {}).get("verdict"),
        "stage": "packet_generated",
        "github_binding": {
            "repo_full_name": REPO_FULL_NAME,
            "packet_path": mods["iapkt_packet_path"](REPO_FULL_NAME, packet_id),
            "default_branch": "main",
            "pr_url": None,
            "pr_number": None,
            "head_sha": None,
            "branch": None,
        },
        "movement_classes": movement,
        "obligation_graph": obligation_graph,
        "portkey_binding": {
            "provider_slug": "",
            "resolved_model": "",
            "guardrail_id": None,
            "config_id": None,
            "webhook_url": None,
            "reconcile_status": "pending",
            "reconciled_at": None,
            "required_metadata_keys": [
                "ia_packet_id",
                "ia_revision_id",
                "ia_review_run_id",
                "ia_content_hash",
                "ia_verdict",
            ],
        },
        "packet_body": {
            "projection_schema": projection["schema_version"],
            "packet_reference": projection["packet_reference"],
            "decision": decision_packet.get("decision"),
            "movement": movement,
            "missing_proof": decision_packet.get("missing_proof"),
            "attached_proof": [],
            "access_request": {"raw_request": cfg["access_request"]},
            "approval_posture": decision_packet.get("approval_posture"),
            "blocked_claims": decision_packet.get("blocked_claims"),
            "safety_state": decision_packet.get("safety_state"),
        },
        "signatures": [],
        "audit_trail": [
            {
                "at": GENERATED_AT,
                "event": "packet_materialized",
                "detail": {"source": "scripts/build_packets.py", "scenario": cfg["scenario"]},
            }
        ],
    }
    body["content_hash"] = mods["iapkt_content_hash"](body)
    ready, blockers = _obligations_ready(body["obligation_graph"])
    body["portkey_binding"]["obligations_ready"] = ready
    body["portkey_binding"]["obligation_blockers"] = blockers
    return body


def _obligations_ready(graph: dict[str, Any]) -> tuple[bool, list[str]]:
    blockers: list[str] = []
    for ob in graph.get("obligations") or []:
        if ob.get("kind") == "approval" and ob.get("status") != "approved":
            blockers.append(f"{ob.get('id')}: {ob.get('status')}")
    return (len(blockers) == 0, blockers)


def main() -> int:
    mods = _import_agent_demo()
    written: list[Path] = []

    for cfg in APP_SCENARIOS:
        scenario = cfg["scenario"]
        if scenario not in mods["SCENARIOS"]:
            print(f"SKIP unknown scenario: {scenario}", file=sys.stderr)
            continue
        decision_packet = mods["build_scenario_packet"](scenario)
        iapkt = _build_iapkt(mods=mods, cfg=cfg, decision_packet=decision_packet)
        rel_path = iapkt["github_binding"]["packet_path"]
        out = REPO_ROOT / rel_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(mods["serialize_iapkt"](iapkt), encoding="utf-8")
        written.append(out)
        print(f"Wrote {out.relative_to(REPO_ROOT)}")

    manifest = {
        "generated_at": GENERATED_AT,
        "repo": REPO_FULL_NAME,
        "packets": [str(p.relative_to(REPO_ROOT)) for p in written],
    }
    manifest_path = REPO_ROOT / "ia" / "packets" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {manifest_path.relative_to(REPO_ROOT)} ({len(written)} packets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
