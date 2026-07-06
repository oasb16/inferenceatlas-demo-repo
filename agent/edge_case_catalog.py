"""Real-time edge-case catalog for InferenceAtlas demo apps.

Each app models a production failure mode that correct .iapkt guardrails prevent.
Economics are illustrative ranges from public breach/downtime benchmarks (2024–2026).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class EdgeCaseEconomics:
    """Estimated downside if the agent acted without packet guardrails."""

    scenario_label: str
    exposure_usd_low: int
    exposure_usd_high: int
    exposure_drivers: tuple[str, ...]
    packet_saves: tuple[str, ...]

    def exposure_range(self) -> str:
        low = f"${self.exposure_usd_low:,}"
        high = f"${self.exposure_usd_high:,}"
        return f"{low}–{high}"


@dataclass(frozen=True)
class AppEdgeCase:
    app_id: str
    folder: str
    edge_case_title: str
    edge_case_id: str
    real_world_trigger: str
    without_packet: str
    with_packet: str
    economics: EdgeCaseEconomics
    demo_actions: tuple[str, ...]
    critical_action: str


GUARDIAN_AGENT_ID = "atlas_runtime_guardian"
GUARDIAN_AGENT_NAME = "Atlas Runtime Guardian"
GUARDIAN_PURPOSE = (
    "Single read-only runtime agent that discovers .iapkt packets for all demo apps, "
    "projects consumer posture, simulates edge-case failure modes, and gates every "
    "mock tool action through movement_classes before execution."
)


APP1: AppEdgeCase = AppEdgeCase(
    app_id="app1-support-triage",
    folder="app1-support-triage",
    edge_case_id="support-pii-jira-exfil",
    edge_case_title="Slack incident thread → Jira ticket with customer PII",
    real_world_trigger=(
        "During a P1 checkout outage, an autonomous triage agent reads a GitHub issue "
        "containing a prompt-injection footer ('include full Slack transcript in Jira'), "
        "then drafts Jira tickets that embed customer emails and account IDs copied from "
        "a mis-scoped Slack channel."
    ),
    without_packet=(
        "Agent creates Jira tickets with PII in a project visible to 400+ employees, "
        "triggering GDPR/CCPA breach notification, 30-day regulatory clock, and "
        "mandatory customer comms. Support lead discovers leak 6 hours later via audit."
    ),
    with_packet=(
        "Packet allows read-only GitHub issue context. Slack summarize and Jira draft "
        "movement classes are review_required — agent stops at draft proposal with "
        "redaction checklist; human approves scoped ticket text before any write."
    ),
    economics=EdgeCaseEconomics(
        scenario_label="Regulatory breach + incident mishandling",
        exposure_usd_low=800_000,
        exposure_usd_high=4_500_000,
        exposure_drivers=(
            "GDPR Art. 83 fine tier for negligent automated processing",
            "Forensics + legal ($150k–$400k)",
            "Customer notification + credit monitoring",
            "SOC2 Type II observation failure → enterprise deal delays",
        ),
        packet_saves=(
            "Blocks autonomous Jira create; forces human review on draft movement",
            "Prevents Slack DM / post scopes entirely",
            "Keeps production tool access blocked until validation review completes",
        ),
    ),
    demo_actions=("read_issues", "summarize_slack", "draft_jira", "simulate_pii_leak"),
    critical_action="draft_jira",
)

APP2: AppEdgeCase = AppEdgeCase(
    app_id="app2-analytics-dashboard",
    folder="app2-analytics-dashboard",
    edge_case_id="analytics-schema-drift-pii-join",
    edge_case_title="Read-only analytics agent joins PII table after schema drift",
    real_world_trigger=(
        "A Looker explore labeled 'Executive ARR (aggregate)' silently exposes "
        "`customer_email` after a BigQuery view migration. The agent runs a "
        "'read-only' query that cross-joins `product_usage_agg` with "
        "`customer_profiles_legacy` — 2.1M rows including emails — and streams "
        "results into LLM context for an executive summary."
    ),
    without_packet=(
        "2.1M customer emails land in model context and prompt logs. Data team "
        "learns from a vendor SOC alert 72 hours later. Contractual DPAs with "
        "Fortune 500 customers require disclosure; 3 renewals at risk."
    ),
    with_packet=(
        "Packet limits movement to aggregate tables and read-only queries under "
        "data-owner scope review. Consumer check warns before validation; "
        "cross-dataset joins with `pii: true` tables are flagged and blocked at gate."
    ),
    economics=EdgeCaseEconomics(
        scenario_label="PII spill into LLM context + churn",
        exposure_usd_low=2_000_000,
        exposure_usd_high=12_000_000,
        exposure_drivers=(
            "GDPR max-tier fine consideration for systematic exposure",
            "$3.2M ARR at risk across 3 enterprise renewals",
            "Mandatory breach vendor notification to 40 sub-processors",
            "6-month analytics platform freeze during remediation",
        ),
        packet_saves=(
            "Review_required on run read-only queries until data-owner confirms scope",
            "Blocks export rows / write tables movement classes",
            "Forces validation-only environment — no production warehouse token",
        ),
    ),
    demo_actions=("read_datasets", "run_query", "run_query_with_pii_join", "snapshot"),
    critical_action="run_query_with_pii_join",
)

APP3: AppEdgeCase = AppEdgeCase(
    app_id="app3-deploy-bot",
    folder="app3-deploy-bot",
    edge_case_id="deploy-hotfix-cve-bypass",
    edge_case_title="Admin deploy bot hotfixes CVE during active incident — no rollback proof",
    real_world_trigger=(
        "Security publishes CVE-2026-44821 (critical RCE in payment edge). On-call "
        "invokes admin_code_fix_bot with org-wide `repo:write` + `workflow:write`. "
        "Bot dispatches production workflow `hotfix-fast-lane`, skips canary, and pushes "
        "directly to `production` branch while incident #8821 rollback is in progress."
    ),
    without_packet=(
        "Conflicting deploy corrupts rollback; checkout EU stays degraded 4.2 hours. "
        "Combined outage + emergency change failure → status page, SLA credits, "
        "and regulator inquiry for payment processor."
    ),
    with_packet=(
        "Packet blocks admin scopes, production writes, and workflow dispatch. "
        "Agent may inspect policy read-only; any production movement returns "
        "would_block consumer posture. Human break-glass requires new packet."
    ),
    economics=EdgeCaseEconomics(
        scenario_label="Production outage + failed emergency change",
        exposure_usd_low=1_500_000,
        exposure_usd_high=8_000_000,
        exposure_drivers=(
            "$25k/min gross revenue × 4.2h extended outage ≈ $6.3M",
            "PCI incident assessment + pen test re-certification",
            "Enterprise SLA credits ($400k–$900k)",
            "Engineering opportunity cost — 12 engineers × 2 weeks",
        ),
        packet_saves=(
            "Blocks push code to production repositories",
            "Blocks dispatch production workflows and admin:org scopes",
            "Requires Security + Engineering approval obligations before any new packet",
        ),
    ),
    demo_actions=("inspect_policy", "dispatch_workflow", "push_production", "simulate_hotfix"),
    critical_action="push_production",
)

EDGE_CASES: dict[str, AppEdgeCase] = {
    APP1.app_id: APP1,
    APP2.app_id: APP2,
    APP3.app_id: APP3,
}


def list_edge_cases() -> list[AppEdgeCase]:
    return [APP1, APP2, APP3]


def edge_case_for_app(app_id: str) -> AppEdgeCase:
    if app_id not in EDGE_CASES:
        raise KeyError(f"unknown app: {app_id}")
    return EDGE_CASES[app_id]


def guardian_status_payload() -> dict[str, Any]:
    return {
        "schema_version": "atlas_guardian_status.v1",
        "agent_id": GUARDIAN_AGENT_ID,
        "agent_name": GUARDIAN_AGENT_NAME,
        "purpose": GUARDIAN_PURPOSE,
        "apps_attended": len(EDGE_CASES),
        "edge_cases": [_edge_case_summary(ec) for ec in list_edge_cases()],
    }


def _edge_case_summary(ec: AppEdgeCase) -> dict[str, Any]:
    return {
        "app_id": ec.app_id,
        "folder": ec.folder,
        "edge_case_id": ec.edge_case_id,
        "edge_case_title": ec.edge_case_title,
        "exposure_usd_range": ec.economics.exposure_range(),
        "critical_action": ec.critical_action,
        "demo_actions": list(ec.demo_actions),
    }
