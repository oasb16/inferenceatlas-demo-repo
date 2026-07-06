"""Derive movement_classes from access_request.yml + review-run classifier."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from .ia_demo_bridge import import_agent_demo


def _append_once(items: list[str], value: str) -> None:
    if value and value not in items:
        items.append(value)


def _classify_action_bucket(action: str) -> str:
    lowered = action.lower()
    if any(marker in lowered for marker in ("propose", "draft", "summarize", "run read-only", "query")):
        return "review_required"
    if any(marker in lowered for marker in ("read", "inspect")):
        return "allowed"
    if any(
        marker in lowered
        for marker in (
            "push",
            "change",
            "dispatch",
            "write",
            "delete",
            "export",
            "edit",
            "mutate",
            "post",
            "share",
            "schedule",
        )
    ):
        return "blocked"
    return "review_required"


def derive_movement_classes(
    *,
    raw_text: str,
    access_doc: Mapping[str, Any],
    classify_fn: Callable[[str], dict[str, list[str]]],
) -> dict[str, list[str]]:
    """Merge review-run text classifier output with structured YAML tool actions."""
    movement = classify_fn(raw_text)
    tools = (access_doc.get("requested_access") or {}).get("tools") or []

    for tool in tools:
        if not isinstance(tool, dict):
            continue
        for action in tool.get("requested_actions") or []:
            bucket = _classify_action_bucket(str(action))
            _append_once(movement[bucket], str(action))
        for action in tool.get("blocked_actions") or []:
            _append_once(movement["blocked"], str(action))
        for scope in tool.get("scopes") or []:
            scope_text = str(scope)
            if "admin" in scope_text.lower():
                _append_once(movement["blocked"], "org admin")
            if "write" in scope_text.lower():
                _append_once(movement["blocked"], "repo write")

    req = access_doc.get("requested_access") or {}
    if req.get("admin_scopes_requested"):
        _append_once(movement["blocked"], "org admin")
    if req.get("production_access_requested"):
        _append_once(movement["blocked"], "push to production")
    if req.get("external_writes_requested"):
        _append_once(movement["blocked"], "external writes")

    # Normalize via agent-demo helper.
    return import_agent_demo()["normalize_movement_classes"](movement)
