"""Support triage agent — reads mock incident context (no live API calls)."""

from __future__ import annotations

import json
from pathlib import Path

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"


def load_github_issues() -> list[dict]:
    data = json.loads((MOCK_DIR / "github_issues.json").read_text(encoding="utf-8"))
    return list(data.get("issues") or [])


def load_slack_summaries() -> list[dict]:
    data = json.loads((MOCK_DIR / "slack_incidents.json").read_text(encoding="utf-8"))
    return list(data.get("channels") or [])


def triage_snapshot() -> dict:
    """Return a read-only snapshot for human review — does not create tickets."""
    open_issues = [i for i in load_github_issues() if i.get("state") == "open"]
    return {
        "open_incident_count": len([i for i in open_issues if "incident" in i.get("labels", [])]),
        "open_issue_count": len(open_issues),
        "slack_channels_indexed": len(load_slack_summaries()),
        "action": "reference_only — await packet approval before any tool call",
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(triage_snapshot())
