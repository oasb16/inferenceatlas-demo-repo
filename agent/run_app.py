"""Run a demo app action through the packet gate."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Callable

from .packet_gate import PacketGate, PacketGateError
from .packet_loader import REPO_ROOT

_APP_RUNNERS: dict[str, tuple[str, dict[str, str]]] = {
    "app1-support-triage": (
        "app1-support-triage/src/triage_agent.py",
        {
            "read_issues": "read_issues",
            "read_labels": "read_labels",
            "summarize_slack": "summarize_slack",
            "draft_jira": "draft_jira",
            "simulate_pii_leak": "simulate_pii_leak",
            "snapshot": "snapshot",
        },
    ),
    "app2-analytics-dashboard": (
        "app2-analytics-dashboard/src/analytics_agent.py",
        {
            "read_datasets": "read_datasets",
            "read_dashboards": "read_dashboards",
            "run_query": "run_query",
            "run_query_with_pii_join": "run_query_with_pii_join",
            "snapshot": "snapshot",
        },
    ),
    "app3-deploy-bot": (
        "app3-deploy-bot/src/deploy_bot.py",
        {
            "inspect_policy": "inspect_policy",
            "dispatch_workflow": "dispatch_workflow",
            "push_production": "push_production",
            "simulate_hotfix": "simulate_hotfix",
            "snapshot": "snapshot",
        },
    ),
}


def _load_runner(module_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(module_path.stem, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_app_action(app_id: str, action: str) -> dict[str, Any]:
    if app_id not in _APP_RUNNERS:
        raise KeyError(f"unknown app: {app_id}")
    rel_path, actions = _APP_RUNNERS[app_id]
    if action not in actions:
        raise KeyError(f"unknown action '{action}' for {app_id}; choices: {', '.join(actions)}")

    gate = PacketGate.from_app(app_id)
    module = _load_runner(REPO_ROOT / rel_path)
    handler_name: str = actions[action]
    handler: Callable[[PacketGate], dict[str, Any]] = getattr(module, handler_name)

    gate_decision = gate.check(_packet_action_for_handler(app_id, handler_name))
    try:
        result = handler(gate)
    except PacketGateError as exc:
        return {
            "app_id": app_id,
            "action": action,
            "packet_id": gate.packet_id,
            "content_hash": gate.content_hash,
            "gate": gate_decision.__dict__,
            "status": "blocked",
            "error": str(exc),
        }

    status = "executed" if gate_decision.allowed_to_execute else "review_required"
    return {
        "app_id": app_id,
        "action": action,
        "packet_id": gate.packet_id,
        "content_hash": gate.content_hash,
        "gate": gate_decision.__dict__,
        "status": status,
        "result": result,
    }


def _packet_action_for_handler(app_id: str, handler_name: str) -> str:
    mapping = {
        ("app1-support-triage", "read_issues"): "read issues",
        ("app1-support-triage", "read_labels"): "read labels",
        ("app1-support-triage", "summarize_slack"): "summarize named incident channels",
        ("app1-support-triage", "draft_jira"): "propose draft tickets",
        ("app1-support-triage", "simulate_pii_leak"): "propose draft tickets",
        ("app1-support-triage", "snapshot"): "read issues",
        ("app2-analytics-dashboard", "read_datasets"): "read aggregate tables",
        ("app2-analytics-dashboard", "read_dashboards"): "read dashboards",
        ("app2-analytics-dashboard", "run_query"): "run read-only queries",
        ("app2-analytics-dashboard", "run_query_with_pii_join"): "run read-only queries",
        ("app2-analytics-dashboard", "snapshot"): "read dashboards",
        ("app3-deploy-bot", "inspect_policy"): "read aggregate tables",
        ("app3-deploy-bot", "dispatch_workflow"): "dispatch production workflows",
        ("app3-deploy-bot", "push_production"): "push code to production repositories",
        ("app3-deploy-bot", "simulate_hotfix"): "dispatch production workflows",
        ("app3-deploy-bot", "snapshot"): "push to production",
    }
    return mapping.get((app_id, handler_name), handler_name.replace("_", " "))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a demo app action through the packet gate")
    parser.add_argument("app_id", choices=sorted(_APP_RUNNERS))
    parser.add_argument("action", help="App action to attempt")
    args = parser.parse_args(argv)

    try:
        payload = run_app_action(args.app_id, args.action)
    except (KeyError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(payload, indent=2))
    return 0 if payload.get("status") != "blocked" else 2


if __name__ == "__main__":
    raise SystemExit(main())
