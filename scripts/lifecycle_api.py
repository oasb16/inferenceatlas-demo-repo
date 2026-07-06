"""JSON CLI for InferenceAtlas v1 VC demo — real packet pipeline operations."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.access_request_loader import load_app_access_request, load_access_request_doc  # noqa: E402
from agent.packet_builder import (  # noqa: E402
    AppPacketConfig,
    import_agent_demo,
    write_app_packet_artifacts,
)
from agent.packet_gate import PacketGate  # noqa: E402
from agent.packet_loader import REPO_ROOT as AGENT_ROOT, load_packet, load_registry  # noqa: E402
from agent.run_app import run_app_action  # noqa: E402

APP_CONFIGS: dict[str, AppPacketConfig] = {
    "app1-support-triage": AppPacketConfig(
        app_id="app1-support-triage",
        folder="app1-support-triage",
        packet_id="ia-agent-access-support-triage-v0",
        run_id="ia-demo-run-app1-support-triage",
    ),
    "app2-analytics-dashboard": AppPacketConfig(
        app_id="app2-analytics-dashboard",
        folder="app2-analytics-dashboard",
        packet_id="ia-agent-access-read-only-analytics-v0",
        run_id="ia-demo-run-app2-analytics",
    ),
    "app3-deploy-bot": AppPacketConfig(
        app_id="app3-deploy-bot",
        folder="app3-deploy-bot",
        packet_id="ia-agent-access-admin-code-fix-v0",
        run_id="ia-demo-run-app3-deploy-bot",
    ),
}

DEFAULT_ACTIONS = {
    "app1-support-triage": "read_issues",
    "app2-analytics-dashboard": "read_datasets",
    "app3-deploy-bot": "push_production",
}


def cmd_list_apps() -> dict:
    registry = load_registry()
    apps = []
    for app in registry.get("apps") or []:
        app_id = str(app.get("id") or "")
        cfg = APP_CONFIGS.get(app_id)
        apps.append(
            {
                "app_id": app_id,
                "folder": app.get("folder"),
                "risk_tier": app.get("risk_tier"),
                "packet_id": app.get("packet_id"),
                "run_id": cfg.run_id if cfg else None,
                "default_action": DEFAULT_ACTIONS.get(app_id),
                "description": app.get("description"),
            }
        )
    return {"schema_version": "demo_lifecycle.v0", "apps": apps}


def cmd_load_access_request(app_id: str) -> dict:
    cfg = APP_CONFIGS.get(app_id)
    if not cfg:
        raise SystemExit(f"unknown app: {app_id}")
    doc, access_request, raw_text = load_app_access_request(cfg.folder)
    return {
        "app_id": app_id,
        "access_request_path": f"{cfg.folder}/access_request.yml",
        "raw_text": raw_text,
        "structured": {
            "agent_name": access_request.agent_name,
            "purpose": access_request.purpose,
            "environment": access_request.environment,
            "tools": [
                {"system": t.system, "requested_actions": list(t.requested_actions), "scopes": list(t.scopes)}
                for t in access_request.requested_tools
            ],
        },
        "yaml_doc": doc,
    }


def cmd_build(app_id: str) -> dict:
    cfg = APP_CONFIGS.get(app_id)
    if not cfg:
        raise SystemExit(f"unknown app: {app_id}")
    mods = import_agent_demo()
    artifacts = write_app_packet_artifacts(cfg, mods=mods)
    trace_path = artifacts["pipeline_trace"]
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    packet = load_packet(artifacts["packet"])
    return {
        "app_id": app_id,
        "packet_id": cfg.packet_id,
        "run_id": cfg.run_id,
        "content_hash": packet.get("content_hash"),
        "movement_classes": packet.get("movement_classes"),
        "verdict_class": packet.get("verdict_class"),
        "iapkt_path": str(artifacts["packet"].relative_to(REPO_ROOT)),
        "review_run_path": str(artifacts["review_run"].relative_to(REPO_ROOT)),
        "pipeline_trace": trace,
        "decision": (packet.get("packet_body") or {}).get("decision"),
        "approval_posture": (packet.get("packet_body") or {}).get("approval_posture"),
    }


def cmd_discover_packet(app_id: str) -> dict:
    gate = PacketGate.from_app(app_id)
    packet = gate.packet
    return {
        "app_id": app_id,
        "packet_id": gate.packet_id,
        "content_hash": gate.content_hash,
        "movement_classes": gate.movement,
        "stage": packet.get("stage"),
        "obligation_blockers": [
            f"{ob.get('id')}: {ob.get('status')}"
            for ob in (packet.get("obligation_graph") or {}).get("obligations") or []
            if isinstance(ob, dict) and ob.get("kind") == "approval" and ob.get("status") != "approved"
        ],
    }


def cmd_run_action(app_id: str, action: str) -> dict:
    return run_app_action(app_id, action)


def cmd_packet_summary(packet_id: str) -> dict:
    for path in (AGENT_ROOT / "ia" / "packets").rglob("*.iapkt"):
        packet = load_packet(path)
        if str(packet.get("packet_id")) == packet_id:
            body = packet.get("packet_body") or {}
            return {
                "packet_id": packet_id,
                "content_hash": packet.get("content_hash"),
                "revision_id": packet.get("revision_id"),
                "run_id": packet.get("run_id"),
                "movement_classes": packet.get("movement_classes"),
                "decision": body.get("decision"),
                "approval_posture": body.get("approval_posture"),
                "path": str(path.relative_to(REPO_ROOT)),
            }
    raise SystemExit(f"packet not found: {packet_id}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Demo repo lifecycle JSON API")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-apps")
    p_load = sub.add_parser("load-access-request")
    p_load.add_argument("--app", required=True)
    p_build = sub.add_parser("build")
    p_build.add_argument("--app", required=True)
    p_disc = sub.add_parser("discover")
    p_disc.add_argument("--app", required=True)
    p_run = sub.add_parser("run-action")
    p_run.add_argument("--app", required=True)
    p_run.add_argument("--action", required=True)
    p_sum = sub.add_parser("packet-summary")
    p_sum.add_argument("--packet-id", required=True)

    args = parser.parse_args()
    handlers = {
        "list-apps": lambda: cmd_list_apps(),
        "load-access-request": lambda: cmd_load_access_request(args.app),
        "build": lambda: cmd_build(args.app),
        "discover": lambda: cmd_discover_packet(args.app),
        "run-action": lambda: cmd_run_action(args.app, args.action),
        "packet-summary": lambda: cmd_packet_summary(args.packet_id),
    }
    payload = handlers[args.command]()
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
