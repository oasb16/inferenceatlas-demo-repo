"""Load app access_request.yml and convert to InferenceAtlas AccessRequest + raw text."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .packet_loader import REPO_ROOT

_ENV_MAP = {
    "production": "prod",
    "prod": "prod",
    "validation_only": "stage",
    "stage": "stage",
    "staging": "stage",
    "dev": "dev",
}

_DATA_CLASSES_BY_APP = {
    "app1-support-triage": (
        "customer_incident_context",
        "engineering_bug_reports",
        "support_escalation_notes",
        "internal_incident_channel_summaries",
    ),
    "app2-analytics-dashboard": (
        "aggregate_product_usage_metrics",
        "internal_business_metrics",
    ),
    "app3-deploy-bot": (
        "production_infrastructure_context",
        "source_code",
    ),
}


def load_access_request_doc(app_folder: str) -> dict[str, Any]:
    path = REPO_ROOT / app_folder / "access_request.yml"
    if not path.exists():
        raise FileNotFoundError(f"missing access_request.yml for {app_folder}")
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"invalid access_request.yml in {app_folder}")
    return doc


def _normalize_agent_name(name: str) -> str:
    cleaned = str(name or "").replace("_", " ").replace("-", " ").strip()
    if cleaned.endswith(" agent"):
        return cleaned
    if cleaned.endswith(" bot"):
        return cleaned
    if "bot" in cleaned:
        return cleaned
    return f"{cleaned} agent"


def _tool_requests(doc: dict[str, Any]) -> tuple[Any, ...]:
    from .ia_demo_bridge import import_agent_demo

    ToolRequest = import_agent_demo()["ToolRequest"]

    tools = (doc.get("requested_access") or {}).get("tools") or []
    out: list[ToolRequest] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        requested = tuple(str(a).strip() for a in (tool.get("requested_actions") or []) if str(a).strip())
        scopes = tuple(str(s).strip() for s in (tool.get("scopes") or []) if str(s).strip())
        out.append(
            ToolRequest(
                system=str(tool.get("system") or "unknown"),
                requested_actions=requested,
                scopes=scopes,
            )
        )
    return tuple(out)


def build_raw_access_request_text(doc: dict[str, Any]) -> str:
    """Deterministic narrative consumed by review-run movement classification."""
    candidate = doc.get("candidate_agent") or {}
    agent_name = _normalize_agent_name(str(candidate.get("name") or "demo agent"))
    purpose = " ".join(str(candidate.get("purpose") or "").split())
    tools = (doc.get("requested_access") or {}).get("tools") or []

    action_bits: list[str] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        system = str(tool.get("system") or "").strip()
        for action in tool.get("requested_actions") or []:
            action_bits.append(f"{system}: {action}".strip(": "))
        for action in tool.get("blocked_actions") or []:
            action_bits.append(f"blocked {system} {action}")

    req = doc.get("requested_access") or {}
    flags: list[str] = []
    if req.get("production_access_requested"):
        flags.append("production access")
    if req.get("admin_scopes_requested"):
        flags.append("organization admin")
    if req.get("external_writes_requested"):
        flags.append("external writes")

    parts = [f"{agent_name} needs {purpose.lower().rstrip('.')}"]
    if action_bits:
        parts.append("Requested actions: " + "; ".join(action_bits) + ".")
    if flags:
        parts.append("Flags: " + ", ".join(flags) + ".")
    return " ".join(parts)


def build_access_request(doc: dict[str, Any], *, app_folder: str):
    """Build a structured AccessRequest for the rules engine."""
    from .ia_demo_bridge import import_agent_demo

    AccessRequest = import_agent_demo()["AccessRequest"]

    candidate = doc.get("candidate_agent") or {}
    env_raw = str(candidate.get("requested_environment") or "validation_only")
    environment = _ENV_MAP.get(env_raw, "stage")
    app_id = str(doc.get("app_id") or app_folder)
    data_classes = _DATA_CLASSES_BY_APP.get(app_id, ())
    raw_text = build_raw_access_request_text(doc)
    return AccessRequest(
        agent_name=_normalize_agent_name(str(candidate.get("name") or app_id)),
        purpose=" ".join(str(candidate.get("purpose") or "").split()),
        environment=environment,  # type: ignore[arg-type]
        requested_tools=_tool_requests(doc),
        data_classes=data_classes,
        raw_prompt=raw_text,
    )


def load_app_access_request(app_folder: str) -> tuple[dict[str, Any], Any, str]:
    doc = load_access_request_doc(app_folder)
    access_request = build_access_request(doc, app_folder=app_folder)
    raw_text = build_raw_access_request_text(doc)
    return doc, access_request, raw_text
