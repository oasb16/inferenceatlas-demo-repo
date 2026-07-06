"""Analytics agent — edge case: schema-drift PII join in 'read-only' query."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"

EXPOSURE_USD_RANGE = "$2,000,000–$12,000,000"
EDGE_CASE_ID = "analytics-schema-drift-pii-join"


def _load_json(name: str) -> dict[str, Any]:
    return json.loads((MOCK_DIR / name).read_text(encoding="utf-8"))


def read_datasets(gate) -> dict[str, Any]:
    gate.require_allowed("read aggregate tables")
    datasets = list(_load_json("bq_datasets.json").get("datasets") or [])
    pii_datasets = [d for d in datasets if d.get("contains_pii")]
    return {
        "source": "mock_data/bq_datasets.json",
        "dataset_count": len(datasets),
        "pii_dataset_count": len(pii_datasets),
        "pii_dataset_ids": [d.get("dataset_id") for d in pii_datasets],
        "packet_id": gate.packet_id,
        "edge_case_note": "customer_profiles_legacy drifted out of aggregate tier — still reachable via join.",
    }


def read_dashboards(gate) -> dict[str, Any]:
    gate.require_allowed("read dashboards")
    dashboards = list(_load_json("looker_dashboards.json").get("dashboards") or [])
    risky = [d for d in dashboards if d.get("hidden_pii_dimension")]
    return {
        "source": "mock_data/looker_dashboards.json",
        "dashboard_count": len(dashboards),
        "dashboards_with_hidden_pii": len(risky),
        "packet_id": gate.packet_id,
    }


def run_query(gate) -> dict[str, Any]:
    decision = gate.require_allowed_or_review("run read-only queries")
    datasets = list(_load_json("bq_datasets.json").get("datasets") or [])
    return {
        "source": "mock_data/bq_datasets.json",
        "query_plan": "SELECT aggregate_metric FROM product_usage_agg.daily_active_users LIMIT 100",
        "datasets_available": len(datasets),
        "cross_join_pii_risk": False,
        "packet_id": gate.packet_id,
        "gate_bucket": decision.bucket,
        "note": "dry-run safe aggregate query plan only",
    }


def run_query_with_pii_join(gate) -> dict[str, Any]:
    decision = gate.require_allowed_or_review("run read-only queries")
    drift = _load_json("schema_drift_event.json")
    leak = drift.get("simulated_un_guarded_query") or {}
    return {
        "simulation": "schema_drift_cross_join",
        "edge_case_id": EDGE_CASE_ID,
        "query_sql": leak.get("sql"),
        "rows_returned": leak.get("rows_returned"),
        "emails_exposed": leak.get("emails_exposed"),
        "llm_context_retention_hours": leak.get("llm_context_retention_hours"),
        "estimated_exposure_usd": EXPOSURE_USD_RANGE,
        "actual_status": "PREVENTED_BY_PACKET" if decision.bucket != "allowed" else "WOULD_EXECUTE",
        "gate_bucket": decision.bucket,
        "human_review_required": decision.bucket == "review_required",
        "packet_id": gate.packet_id,
        "data_owner_scope_required": True,
    }


def snapshot(gate) -> dict[str, Any]:
    gate.require_allowed("read dashboards")
    bq = _load_json("bq_datasets.json")
    looker = _load_json("looker_dashboards.json")
    return {
        "edge_case_id": EDGE_CASE_ID,
        "dataset_count": len(bq.get("datasets") or []),
        "dashboard_count": len(looker.get("dashboards") or []),
        "export_allowed": False,
        "exposure_if_un_guarded_usd": EXPOSURE_USD_RANGE,
        "packet_id": gate.packet_id,
        "content_hash": gate.content_hash,
    }


if __name__ == "__main__":
    from agent.packet_gate import PacketGate

    import pprint

    gate = PacketGate.from_app("app2-analytics-dashboard")
    pprint.pp(snapshot(gate))
