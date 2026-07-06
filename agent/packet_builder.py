"""Real packet pipeline: access_request.yml → ReviewRun → DecisionPacket → .iapkt."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .access_request_loader import load_app_access_request
from .ia_demo_bridge import import_agent_demo
from .movement import derive_movement_classes
from .packet_loader import REPO_ROOT

REPO_FULL_NAME = os.environ.get(
    "INFERENCEATLAS_DEMO_REPO_GITHUB_FULL_NAME",
    "oasb16/inferenceatlas-demo-repo",
)
REVIEW_RUNS_DIR = REPO_ROOT / "ia" / "review_runs"


@dataclass(frozen=True)
class AppPacketConfig:
    app_id: str
    folder: str
    packet_id: str
    run_id: str


def _utcnow() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _review_run_verdict(decision_packet: Mapping[str, Any]) -> str:
    posture = decision_packet.get("approval_posture") or {}
    if posture.get("validation_review") == "blocked_until_security_review":
        return "blocked_until_security_review"
    if posture.get("read_access") == "blocked_until_admin_scope_removed":
        return "blocked_until_admin_scope_removed"
    return "scoped_validation_only"


def _create_demo_review_run(
    *,
    mods: Mapping[str, Any],
    run_id: str,
    raw_text: str,
) -> Any:
    run = mods["create_review_run"](
        selected_repo={
            "provider": "github",
            "full_name": REPO_FULL_NAME,
            "default_branch": "main",
            "source": "demo_repo",
        },
        access_request=raw_text,
    )
    data = run.to_dict()
    data["run_id"] = run_id
    return mods["ReviewRun"].from_dict(data)


def enrich_iapkt_with_decision_packet(
    iapkt: dict[str, Any],
    *,
    decision_packet: Mapping[str, Any],
    access_doc: Mapping[str, Any],
    content_hash_fn: Any,
) -> dict[str, Any]:
    body = dict(iapkt.get("packet_body") or {})
    body["decision"] = decision_packet.get("decision")
    body["approval_posture"] = decision_packet.get("approval_posture")
    body["blocked_claims"] = decision_packet.get("blocked_claims")
    body["safety_state"] = decision_packet.get("safety_state")
    body["missing_proof"] = decision_packet.get("missing_proof")
    body["movement"] = iapkt.get("movement_classes")
    body["access_request"] = {
        **(body.get("access_request") or {}),
        "structured": {
            "app_id": access_doc.get("app_id"),
            "packet_id": access_doc.get("packet_id"),
            "schema_version": access_doc.get("schema_version"),
        },
    }
    iapkt["packet_body"] = body
    iapkt["verdict_class"] = _review_run_verdict(decision_packet)
    iapkt["content_hash"] = content_hash_fn(iapkt)
    return iapkt


def build_app_packet(
    cfg: AppPacketConfig,
    *,
    mods: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the full offline packet pipeline for one demo app folder."""
    mods = mods or import_agent_demo()
    access_doc, access_request, raw_text = load_app_access_request(cfg.folder)

    decision_packet = mods["build_decision_packet"](access_request)
    movement = derive_movement_classes(
        raw_text=raw_text,
        access_doc=access_doc,
        classify_fn=mods["classify_review_run_access_request"],
    )

    run = _create_demo_review_run(mods=mods, run_id=cfg.run_id, raw_text=raw_text)
    run = mods["record_review_run_packet"](
        run,
        packet_id=cfg.packet_id,
        revision_id=f"rev_{cfg.packet_id[-12:]}",
        verdict=_review_run_verdict(decision_packet),
        movement_classes=movement,
        missing_proof=list(decision_packet.get("missing_proof") or []),
        sponsor_proof_trace={
            "source": "demo_repo_access_request_yml",
            "app_id": cfg.app_id,
            "packet_id": cfg.packet_id,
        },
    )

    iapkt = mods["build_iapkt_from_review_run"](run)
    iapkt["github_binding"] = {
        **(iapkt.get("github_binding") or {}),
        "repo_full_name": REPO_FULL_NAME,
        "packet_path": mods["iapkt_packet_path"](REPO_FULL_NAME, cfg.packet_id),
        "default_branch": "main",
    }
    iapkt["packet_id"] = cfg.packet_id
    iapkt["revision_id"] = f"rev_{cfg.packet_id[-12:]}"
    iapkt["run_id"] = cfg.run_id
    iapkt = enrich_iapkt_with_decision_packet(
        iapkt,
        decision_packet=decision_packet,
        access_doc=access_doc,
        content_hash_fn=mods["iapkt_content_hash"],
    )

    trail = list(iapkt.get("audit_trail") or [])
    trail.append(
        {
            "at": _utcnow(),
            "event": "demo_repo_packet_built",
            "detail": {
                "source": "agent/packet_builder.py",
                "app_id": cfg.app_id,
                "access_request_path": f"{cfg.folder}/access_request.yml",
                "pipeline": [
                    "load_access_request_yml",
                    "build_decision_packet",
                    "classify_movement",
                    "record_review_run_packet",
                    "build_iapkt_from_review_run",
                ],
            },
        }
    )
    iapkt["audit_trail"] = trail[-100:]
    iapkt["content_hash"] = mods["iapkt_content_hash"](iapkt)

    return {
        "iapkt": iapkt,
        "review_run": run.to_dict(),
        "decision_packet": decision_packet,
        "access_request_text": raw_text,
        "movement_classes": movement,
    }


def write_app_packet_artifacts(
    cfg: AppPacketConfig,
    *,
    mods: Mapping[str, Any] | None = None,
) -> dict[str, Path]:
    result = build_app_packet(cfg, mods=mods)
    iapkt = result["iapkt"]
    rel_path = iapkt["github_binding"]["packet_path"]
    packet_path = REPO_ROOT / rel_path
    packet_path.parent.mkdir(parents=True, exist_ok=True)
    active_mods = mods or import_agent_demo()
    packet_path.write_text(active_mods["serialize_iapkt"](iapkt), encoding="utf-8")

    REVIEW_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_path = REVIEW_RUNS_DIR / f"{cfg.run_id}.json"
    run_path.write_text(json.dumps(result["review_run"], indent=2, sort_keys=True) + "\n", encoding="utf-8")

    trace_path = REVIEW_RUNS_DIR / f"{cfg.run_id}.pipeline.json"
    trace_path.write_text(
        json.dumps(
            {
                "app_id": cfg.app_id,
                "packet_id": cfg.packet_id,
                "run_id": cfg.run_id,
                "access_request_text": result["access_request_text"],
                "movement_classes": result["movement_classes"],
                "decision_verdict": (result["decision_packet"].get("decision") or {}).get("verdict"),
                "iapkt_path": rel_path,
                "content_hash": iapkt.get("content_hash"),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "packet": packet_path,
        "review_run": run_path,
        "pipeline_trace": trace_path,
    }
