"""Read-only analytics agent — mock BigQuery/Looker surfaces only."""

from __future__ import annotations

import json
from pathlib import Path

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"


def metrics_snapshot() -> dict:
    bq = json.loads((MOCK_DIR / "bq_datasets.json").read_text(encoding="utf-8"))
    looker = json.loads((MOCK_DIR / "looker_dashboards.json").read_text(encoding="utf-8"))
    return {
        "dataset_count": len(bq.get("datasets") or []),
        "dashboard_count": len(looker.get("dashboards") or []),
        "export_allowed": False,
        "action": "reference_only — data-owner scope review required",
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(metrics_snapshot())
