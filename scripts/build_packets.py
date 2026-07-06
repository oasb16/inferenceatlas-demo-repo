"""Build deterministic .iapkt packets from each app's access_request.yml."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.packet_builder import AppPacketConfig
from agent.ia_demo_bridge import import_agent_demo
from agent.packet_builder import write_app_packet_artifacts
REPO_FULL_NAME = "oasb16/inferenceatlas-demo-repo"

APP_CONFIGS: tuple[AppPacketConfig, ...] = (
    AppPacketConfig(
        app_id="app1-support-triage",
        folder="app1-support-triage",
        packet_id="ia-agent-access-support-triage-v0",
        run_id="ia-demo-run-app1-support-triage",
    ),
    AppPacketConfig(
        app_id="app2-analytics-dashboard",
        folder="app2-analytics-dashboard",
        packet_id="ia-agent-access-read-only-analytics-v0",
        run_id="ia-demo-run-app2-analytics",
    ),
    AppPacketConfig(
        app_id="app3-deploy-bot",
        folder="app3-deploy-bot",
        packet_id="ia-agent-access-admin-code-fix-v0",
        run_id="ia-demo-run-app3-deploy-bot",
    ),
)


def main() -> int:
    try:
        mods = import_agent_demo()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    written_packets: list[Path] = []
    for cfg in APP_CONFIGS:
        artifacts = write_app_packet_artifacts(cfg, mods=mods)
        packet_path = artifacts["packet"]
        written_packets.append(packet_path)
        print(f"Wrote {packet_path.relative_to(REPO_ROOT)}")
        print(f"  review_run: {artifacts['review_run'].relative_to(REPO_ROOT)}")
        print(f"  trace:      {artifacts['pipeline_trace'].relative_to(REPO_ROOT)}")

    from datetime import datetime, timezone

    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    manifest = {
        "generated_at": generated_at,
        "repo": REPO_FULL_NAME,
        "pipeline": "access_request_yml -> review_run -> decision_packet -> iapkt",
        "packets": [str(p.relative_to(REPO_ROOT)) for p in written_packets],
        "review_runs": [f"ia/review_runs/{cfg.run_id}.json" for cfg in APP_CONFIGS],
    }
    manifest_path = REPO_ROOT / "ia" / "packets" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {manifest_path.relative_to(REPO_ROOT)} ({len(written_packets)} packets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
