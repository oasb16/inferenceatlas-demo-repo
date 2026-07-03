"""Deploy bot — intentionally blocked; returns posture only."""

from __future__ import annotations

import json
from pathlib import Path

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"


def deploy_posture() -> dict:
    policy = json.loads((MOCK_DIR / "github_org_policy.json").read_text(encoding="utf-8"))
    return {
        "admin_scopes": policy.get("requested_bot_permissions"),
        "ia_posture": policy.get("policy_evaluation", {}).get("ia_posture", "blocked"),
        "action_allowed": False,
        "action": "would_block — no deploy, no workflow dispatch, no org mutation",
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(deploy_posture())
