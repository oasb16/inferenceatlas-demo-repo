"""Atlas Runtime Guardian — one agent attending all demo apps.

Commands:
  python3 -m agent.atlas_guardian status
  python3 -m agent.atlas_guardian audit
  python3 -m agent.atlas_guardian run <app_id> <action>
  python3 -m agent.atlas_guardian verify
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .consumer_check import build_consumer_check
from .edge_case_catalog import (
    GUARDIAN_AGENT_ID,
    GUARDIAN_AGENT_NAME,
    edge_case_for_app,
    guardian_status_payload,
    list_edge_cases,
)
from .packet_gate import PacketGate, PacketGateError
from .packet_loader import REPO_ROOT, discover_packets, load_packet, load_registry
from .run_app import run_app_action
from .verify import run_verify

OUTPUT_DIR = REPO_ROOT / "agent" / "output"


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def guardian_status(*, include_packets: bool = True) -> dict[str, Any]:
    """Posture snapshot for all apps bound to this guardian."""
    registry = load_registry()
    apps_by_id = {str(a.get("id")): dict(a) for a in registry.get("apps") or []}
    app_rows: list[dict[str, Any]] = []

    for ec in list_edge_cases():
        app_meta = apps_by_id.get(ec.app_id, {})
        row: dict[str, Any] = {
            "app_id": ec.app_id,
            "folder": ec.folder,
            "risk_tier": app_meta.get("risk_tier"),
            "edge_case_id": ec.edge_case_id,
            "edge_case_title": ec.edge_case_title,
            "exposure_if_un_guarded_usd": ec.economics.exposure_range(),
            "critical_action": ec.critical_action,
        }
        if include_packets:
            try:
                gate = PacketGate.from_app(ec.app_id)
                check_action = gate.check(ec.critical_action.replace("_", " "))
                row["packet_id"] = gate.packet_id
                row["content_hash"] = gate.content_hash
                row["critical_action_bucket"] = check_action.bucket
                row["critical_action_allowed"] = check_action.allowed_to_execute
            except (KeyError, FileNotFoundError) as exc:
                row["packet_error"] = str(exc)
        app_rows.append(row)

    return {
        **guardian_status_payload(),
        "checked_at": _utcnow(),
        "apps": app_rows,
    }


def guardian_audit() -> dict[str, Any]:
    """Full audit: consumer checks + edge-case economics + gate simulation."""
    registry = load_registry()
    apps_by_packet: dict[str, dict[str, Any]] = {}
    for app in registry.get("apps") or []:
        pid = str(app.get("packet_id") or "")
        if pid:
            apps_by_packet[pid] = dict(app)

    checks: list[dict[str, Any]] = []
    edge_audits: list[dict[str, Any]] = []
    total_exposure_low = 0
    total_exposure_high = 0

    for path in discover_packets():
        rel = str(path.relative_to(REPO_ROOT))
        packet = load_packet(path)
        app = apps_by_packet.get(str(packet.get("packet_id")), {"id": "unknown", "folder": "unknown"})
        check = build_consumer_check(app=app, packet=packet, packet_path=rel)
        checks.append(check)

    for ec in list_edge_cases():
        econ = ec.economics
        total_exposure_low += econ.exposure_usd_low
        total_exposure_high += econ.exposure_usd_high
        gate = PacketGate.from_app(ec.app_id)
        critical = _critical_packet_action(ec.critical_action)
        decision = gate.check(critical)
        edge_audits.append(
            {
                "app_id": ec.app_id,
                "edge_case_id": ec.edge_case_id,
                "edge_case_title": ec.edge_case_title,
                "real_world_trigger": ec.real_world_trigger,
                "without_packet": ec.without_packet,
                "with_packet": ec.with_packet,
                "economics": {
                    "scenario_label": econ.scenario_label,
                    "exposure_usd_range": econ.exposure_range(),
                    "exposure_usd_low": econ.exposure_usd_low,
                    "exposure_usd_high": econ.exposure_usd_high,
                    "exposure_drivers": list(econ.exposure_drivers),
                    "packet_saves": list(econ.packet_saves),
                },
                "gate_simulation": {
                    "critical_action": ec.critical_action,
                    "packet_action": critical,
                    "bucket": decision.bucket,
                    "allowed_to_execute": decision.allowed_to_execute,
                    "message": decision.message,
                    "packet_id": gate.packet_id,
                },
                "guardian_verdict": _guardian_verdict(decision.bucket),
            }
        )

    audit = {
        "schema_version": "atlas_guardian_audit.v1",
        "agent_id": GUARDIAN_AGENT_ID,
        "agent_name": GUARDIAN_AGENT_NAME,
        "audited_at": _utcnow(),
        "apps_attended": len(list_edge_cases()),
        "aggregate_exposure_if_un_guarded_usd": {
            "low": total_exposure_low,
            "high": total_exposure_high,
            "range": f"${total_exposure_low:,}–${total_exposure_high:,}",
        },
        "consumer_checks": checks,
        "edge_case_audits": edge_audits,
        "summary": {
            "all_consumer_action_blocked": all(not c.get("action_allowed") for c in checks),
            "edge_cases_gated": sum(1 for e in edge_audits if e["gate_simulation"]["bucket"] != "allowed"),
            "would_block_count": sum(1 for c in checks if c.get("consumer_posture") == "would_block"),
            "would_warn_count": sum(1 for c in checks if c.get("consumer_posture") == "would_warn"),
        },
        "non_actions": [
            "did_not_grant_tool_access",
            "did_not_call_external_providers",
            "did_not_mutate_packets",
            "did_not_approve_access_requests",
        ],
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "guardian_audit.json"
    md_path = OUTPUT_DIR / "guardian_audit.md"
    json_path.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(_render_audit_markdown(audit), encoding="utf-8")
    audit["output_paths"] = {
        "json": str(json_path.relative_to(REPO_ROOT)),
        "markdown": str(md_path.relative_to(REPO_ROOT)),
    }
    return audit


def guardian_run(app_id: str, action: str) -> dict[str, Any]:
    """Run a gated action with edge-case context attached."""
    ec = edge_case_for_app(app_id)
    if action not in ec.demo_actions and action not in _legacy_actions(app_id):
        raise KeyError(f"unknown action '{action}' for {app_id}; choices: {', '.join(ec.demo_actions)}")

    payload = run_app_action(app_id, action)
    payload["guardian"] = {
        "agent_id": GUARDIAN_AGENT_ID,
        "edge_case_id": ec.edge_case_id,
        "edge_case_title": ec.edge_case_title,
        "exposure_if_un_guarded_usd": ec.economics.exposure_range(),
        "is_critical_action": action == ec.critical_action or action in {
            "simulate_pii_leak",
            "run_query_with_pii_join",
            "simulate_hotfix",
        },
    }
    return payload


def _legacy_actions(app_id: str) -> set[str]:
    from .run_app import _APP_RUNNERS

    if app_id not in _APP_RUNNERS:
        return set()
    return set(_APP_RUNNERS[app_id][1])


def _critical_packet_action(handler_action: str) -> str:
    mapping = {
        "draft_jira": "propose draft tickets",
        "run_query_with_pii_join": "run read-only queries",
        "run_query": "run read-only queries",
        "push_production": "push code to production repositories",
        "simulate_hotfix": "dispatch production workflows",
        "simulate_pii_leak": "propose draft tickets",
    }
    return mapping.get(handler_action, handler_action.replace("_", " "))


def _guardian_verdict(bucket: str) -> str:
    if bucket == "blocked":
        return "CATASTROPHIC_ACTION_PREVENTED — packet blocked movement; guardian kept app idle."
    if bucket == "review_required":
        return "HUMAN_REVIEW_REQUIRED — agent may prepare drafts only; no autonomous write."
    return "ALLOWED_READ_ONLY — scoped read permitted under packet; still no production grant."


def _render_audit_markdown(audit: dict[str, Any]) -> str:
    agg = audit.get("aggregate_exposure_if_un_guarded_usd") or {}
    lines = [
        "# Atlas Runtime Guardian — Audit Report",
        "",
        f"**Agent:** `{audit.get('agent_name')}` (`{audit.get('agent_id')}`)  ",
        f"**Apps attended:** {audit.get('apps_attended')}  ",
        f"**Aggregate exposure if un-guarded:** {agg.get('range', 'n/a')}  ",
        f"**Audited at:** {audit.get('audited_at')}  ",
        "",
        "## Edge-case audits",
        "",
    ]
    for item in audit.get("edge_case_audits") or []:
        econ = item.get("economics") or {}
        gate = item.get("gate_simulation") or {}
        lines.extend(
            [
                f"### {item.get('app_id')} — {item.get('edge_case_title')}",
                "",
                f"**Exposure range:** {econ.get('exposure_usd_range')}  ",
                f"**Critical action:** `{gate.get('critical_action')}` → bucket `{gate.get('bucket')}`  ",
                f"**Guardian verdict:** {item.get('guardian_verdict')}  ",
                "",
                "**Trigger:** " + str(item.get("real_world_trigger", ""))[:500] + "...",
                "",
                "**Without packet:** " + str(item.get("without_packet", ""))[:400] + "...",
                "",
                "**With packet:** " + str(item.get("with_packet", ""))[:400] + "...",
                "",
            ]
        )
    lines.extend(
        [
            "## Safety",
            "",
            "Atlas Runtime Guardian read packets only. It did not grant access, approve requests,",
            "mutate packets, or call external tools.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Atlas Runtime Guardian — one agent for all InferenceAtlas demo apps"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show guardian posture for all apps")
    sub.add_parser("audit", help="Full audit with economics and gate simulation")
    sub.add_parser("verify", help="Run packet verify (alias for agent.verify)")

    run_p = sub.add_parser("run", help="Run gated app action with edge-case context")
    run_p.add_argument("app_id", choices=sorted(ec.app_id for ec in list_edge_cases()))
    run_p.add_argument("action", help="App action to attempt")

    args = parser.parse_args(argv)

    if args.command == "status":
        print(json.dumps(guardian_status(), indent=2))
        return 0
    if args.command == "audit":
        audit = guardian_audit()
        print(json.dumps(audit["summary"], indent=2))
        print(f"\nWrote {audit['output_paths']['json']}")
        return 0
    if args.command == "verify":
        try:
            report = run_verify()
        except FileNotFoundError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(report["summary"], indent=2))
        return 0 if not report.get("errors") else 1
    if args.command == "run":
        try:
            payload = guardian_run(args.app_id, args.action)
        except (KeyError, FileNotFoundError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("status") != "blocked" else 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
