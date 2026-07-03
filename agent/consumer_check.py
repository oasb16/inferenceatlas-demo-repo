"""Consumer-check posture projection for demo-repo apps."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping


CONSUMER_CHECK_VERSION = "demo_consumer_check.v0"

_FORBIDDEN_SNIPPETS = (
    "access granted",
    "ia approved",
    "approved by ia",
    "oauth connected",
    "safe to deploy",
    "autonomous action",
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _packet_decision(packet: Mapping[str, Any]) -> dict[str, Any]:
    body = packet.get("packet_body") or {}
    decision = body.get("decision") or {}
    if decision:
        return dict(decision)
    return dict(packet.get("decision") or {})


def _approval_posture(packet: Mapping[str, Any]) -> dict[str, Any]:
    body = packet.get("packet_body") or {}
    return dict(body.get("approval_posture") or packet.get("approval_posture") or {})


def _derive_posture(packet: Mapping[str, Any]) -> str:
    posture = _approval_posture(packet)
    validation = str(posture.get("validation_review") or "")
    production = str(posture.get("production_access") or "")
    write = str(posture.get("write_access") or "")

    if validation == "blocked_until_security_review":
        return "would_block"
    if "blocked_due_to" in write or "blocked_until_admin" in write:
        return "would_block"
    if validation == "allowed" and production == "blocked":
        return "would_warn"
    if validation == "allowed":
        return "would_warn"
    return "reference_only"


def build_consumer_check(
    *,
    app: Mapping[str, Any],
    packet: Mapping[str, Any],
    packet_path: str,
) -> dict[str, Any]:
    decision = _packet_decision(packet)
    posture = _derive_posture(packet)
    movement = dict(packet.get("movement_classes") or {})
    body = packet.get("packet_body") or {}

    missing = body.get("missing_proof") or packet.get("missing_proof") or []
    blocked = body.get("blocked_claims") or packet.get("blocked_claims") or []

    action_allowed = False

    check = {
        "schema_version": CONSUMER_CHECK_VERSION,
        "app_id": app.get("id"),
        "app_folder": app.get("folder"),
        "risk_tier": app.get("risk_tier"),
        "packet_id": packet.get("packet_id"),
        "revision_id": packet.get("revision_id"),
        "content_hash": packet.get("content_hash"),
        "packet_path": packet_path,
        "decision_question": decision.get("question", ""),
        "verdict": decision.get("verdict", ""),
        "review_posture": decision.get("review_posture", ""),
        "consumer_posture": posture,
        "action_allowed": action_allowed,
        "movement_classes": movement,
        "missing_proof_count": len(missing),
        "blocked_claims_count": len(blocked),
        "obligation_blockers": _obligation_blockers(packet),
        "recommended_app_action": _recommended_action(app, posture, movement),
        "checked_at": _utcnow(),
        "non_actions": [
            "did_not_grant_tool_access",
            "did_not_call_provider_or_tool",
            "did_not_mutate_packet",
            "did_not_approve_request",
            "did_not_take_autonomous_action",
        ],
        "invariants": {
            "read_only": True,
            "external_action_taken": False,
            "packet_mutated": False,
            "approval_performed": False,
        },
    }
    _assert_no_forbidden_language(check)
    return check


def _obligation_blockers(packet: Mapping[str, Any]) -> list[str]:
    blockers: list[str] = []
    for ob in (packet.get("obligation_graph") or {}).get("obligations") or []:
        if not isinstance(ob, dict):
            continue
        if ob.get("kind") == "approval" and ob.get("status") != "approved":
            blockers.append(f"{ob.get('id')}: {ob.get('status')}")
    return blockers


def _recommended_action(app: Mapping[str, Any], posture: str, movement: Mapping[str, Any]) -> str:
    folder = app.get("folder", "app")
    if posture == "would_block":
        return f"Keep {folder} idle — packet blocks production/admin movement. Escalate to Security/Engineering."
    if posture == "would_warn":
        allowed = movement.get("allowed") or []
        review = movement.get("review_required") or []
        parts = []
        if allowed:
            parts.append(f"read-only surfaces: {', '.join(allowed)}")
        if review:
            parts.append(f"human review before: {', '.join(review)}")
        return f"Prepare scoped validation for {folder} ({'; '.join(parts)}). No live tool calls."
    return f"Reference packet for {folder} only — no automated action."


def _assert_no_forbidden_language(check: Mapping[str, Any]) -> None:
    blob = " ".join(str(v) for v in check.values()).lower()
    for snippet in _FORBIDDEN_SNIPPETS:
        if snippet in blob:
            raise ValueError(f"forbidden consumer-check language detected: {snippet}")
