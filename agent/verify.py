"""Run verification across all .iapkt packets in this repo."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .consumer_check import build_consumer_check
from .packet_loader import REPO_ROOT, discover_packets, load_packet, load_registry

OUTPUT_DIR = REPO_ROOT / "agent" / "output"


def _index_registry_apps(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    by_packet: dict[str, dict[str, Any]] = {}
    for app in registry.get("apps") or []:
        pid = str(app.get("packet_id") or "")
        if pid:
            by_packet[pid] = dict(app)
    return by_packet


def _fallback_app(packet: dict[str, Any], path: Path) -> dict[str, Any]:
    return {
        "id": packet.get("packet_id"),
        "folder": "unknown",
        "risk_tier": "unknown",
        "packet_id": packet.get("packet_id"),
    }


def run_verify(*, extended: bool = False) -> dict[str, Any]:
    registry = load_registry()
    apps_by_packet = _index_registry_apps(registry)
    packet_paths = discover_packets()

    if not packet_paths:
        raise FileNotFoundError(
            "No .iapkt files found. Run: python3 scripts/build_packets.py"
        )

    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    for path in packet_paths:
        rel = str(path.relative_to(REPO_ROOT))
        try:
            packet = load_packet(path)
            app = apps_by_packet.get(str(packet.get("packet_id")), _fallback_app(packet, path))
            check = build_consumer_check(app=app, packet=packet, packet_path=rel)
            checks.append(check)
        except Exception as exc:  # noqa: BLE001 — collect all failures for report
            errors.append(f"{rel}: {exc}")

    report = {
        "schema_version": "demo_verify_report.v0",
        "repo": str(registry.get("repo_full_name") or "oasb16/inferenceatlas-demo-repo"),
        "packet_count": len(packet_paths),
        "checks_passed": len(checks),
        "errors": errors,
        "all_action_blocked": all(not c.get("action_allowed") for c in checks),
        "apps": checks,
        "summary": _summarize(checks),
    }

    if extended:
        report["extended"] = _extended_harness(checks)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "verify_report.json"
    md_path = OUTPUT_DIR / "verify_report.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(report), encoding="utf-8")
    report["output_paths"] = {"json": str(json_path.relative_to(REPO_ROOT)), "markdown": str(md_path.relative_to(REPO_ROOT))}
    return report


def _summarize(checks: list[dict[str, Any]]) -> dict[str, Any]:
    by_posture: dict[str, int] = {}
    for check in checks:
        posture = str(check.get("consumer_posture") or "unknown")
        by_posture[posture] = by_posture.get(posture, 0) + 1
    return {
        "would_block": by_posture.get("would_block", 0),
        "would_warn": by_posture.get("would_warn", 0),
        "reference_only": by_posture.get("reference_only", 0),
    }


def _extended_harness(checks: list[dict[str, Any]]) -> dict[str, Any]:
    """Optional cross-check via subprocess to avoid local `agent` package shadowing."""
    import subprocess

    demo_path = os.environ.get(
        "INFERENCEATLAS_AGENT_DEMO",
        str(REPO_ROOT.parent / "inferenceatlas-agent-demo"),
    )
    if not Path(demo_path).exists():
        return {"status": "skipped", "reason": f"agent-demo not found at {demo_path}"}

    script = """
import json
from agent.scenarios import SCENARIOS, build_scenario_packet
from agent.verification import build_verification_artifact_for_scenario

out = []
for name in SCENARIOS:
    packet = build_scenario_packet(name)
    artifact = build_verification_artifact_for_scenario(packet, name)
    out.append({
        "scenario": name,
        "packet_id": artifact.get("packet_id"),
        "verification_status": artifact.get("verification_status"),
        "production_access": artifact.get("production_access"),
        "approval_granted": artifact.get("approval_granted"),
    })
print(json.dumps(out))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=demo_path,
            capture_output=True,
            text=True,
            check=True,
        )
        return {"status": "ok", "scenario_verification": json.loads(proc.stdout)}
    except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        return {"status": "error", "reason": str(exc)}


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# InferenceAtlas Demo Repo — Verify Report",
        "",
        f"**Repo:** `{report.get('repo')}`  ",
        f"**Packets checked:** {report.get('packet_count')}  ",
        f"**All action blocked:** {report.get('all_action_blocked')}  ",
        "",
        "## Summary",
        "",
        f"- would_block: {report.get('summary', {}).get('would_block', 0)}",
        f"- would_warn: {report.get('summary', {}).get('would_warn', 0)}",
        f"- reference_only: {report.get('summary', {}).get('reference_only', 0)}",
        "",
        "## Per-app consumer checks",
        "",
    ]
    for check in report.get("apps") or []:
        lines.extend(
            [
                f"### {check.get('app_id')} (`{check.get('app_folder')}`)",
                "",
                f"- **Posture:** `{check.get('consumer_posture')}`",
                f"- **Verdict:** {check.get('verdict')}",
                f"- **Recommended:** {check.get('recommended_app_action')}",
                f"- **Packet:** `{check.get('packet_path')}`",
                "",
            ]
        )
    if report.get("errors"):
        lines.extend(["## Errors", ""])
        for err in report["errors"]:
            lines.append(f"- {err}")
        lines.append("")
    lines.extend(
        [
            "## Safety",
            "",
            "This agent read packets only. It did not grant access, approve requests,",
            "mutate packets, or call external tools.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify InferenceAtlas .iapkt packets for demo apps")
    parser.add_argument("--extended", action="store_true", help="Cross-check with inferenceatlas-agent-demo")
    args = parser.parse_args(argv)

    try:
        report = run_verify(extended=args.extended)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report["summary"], indent=2))
    print(f"\nWrote {report['output_paths']['json']}")
    if report.get("errors"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
