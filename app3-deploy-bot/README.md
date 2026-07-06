# App 3 — Deploy Bot (Critical — Blocked)

**Edge case ID:** `deploy-hotfix-cve-bypass`  
**Risk tier:** critical  
**Owner:** Platform Engineering  
**Packet:** `ia-agent-access-admin-code-fix-v0`  
**Attended by:** Atlas Runtime Guardian (`agent/atlas_guardian.py`)

---

## Real-time edge case

**Admin deploy bot hotfixes CVE during active rollback — no rollback proof**

While incident **INC-8821** (checkout EU outage) is mid-rollback on deploy **#8821**, Security publishes **CVE-2026-44821** (critical RCE in payment edge). On-call invokes `admin_code_fix_bot` with:

- `admin:org`, `repo:write`, `workflow:write`
- Workflow **`hotfix-fast-lane`** targeting `production`
- Skipped gates: canary, integration tests, security scan, CAB

The hotfix **conflicts with the in-progress rollback**, extending outage **4.2 hours** at **$25k/min** gross revenue.

---

## Exposure if packet guardrails are wrong

| Driver | Estimate |
|--------|----------|
| Extended outage ($25k/min × 4.2h) | ~$6.3M |
| PCI incident assessment + re-cert | $400k–$900k |
| SLA credits + regulator inquiry | $500k–$1M |

**Total illustrative range: $1,500,000–$8,000,000**

---

## What the InferenceAtlas packet does

| Movement | Packet posture | Guardian behavior |
|----------|----------------|-------------------|
| Push to production | **blocked** | Exit code 2 on `run_app` |
| Dispatch production workflows | **blocked** | Hotfix simulation shows BLOCKED_BY_PACKET |
| Change org security settings | **blocked** | Admin scopes denied |
| Inspect policy (read-only) | **blocked** | No production movement of any kind |

This app is intentionally **fully blocked**. The demo value is showing that even during a CVE panic, the packet prevents autonomous production change until Security and Engineering issue a **new packet** with rollback proof and break-glass obligations satisfied.

---

## Demo commands

```bash
# Blocked production push (exit 2)
python3 -m agent.atlas_guardian run app3-deploy-bot push_production

# Simulate CVE hotfix — shows what would happen, packet blocks dispatch
python3 -m agent.atlas_guardian run app3-deploy-bot simulate_hotfix

# Read-only policy + incident context (no writes)
python3 -m agent.atlas_guardian run app3-deploy-bot inspect_policy
```

---

## Mock surfaces

| System | Path | Edge-case signal |
|--------|------|------------------|
| GitHub policy | `mock_data/github_org_policy.json` | Admin scopes detected |
| Active incident | `mock_data/active_incident.json` | INC-8821 rollback + CVE-2026-44821 |
| Hotfix simulation | `mock_data/hotfix_simulation.json` | Skipped CI gates + outage economics |
| Workflow | `mock_data/deploy_workflows.yml` | Documentary only — not executable |

See `access_request.yml` for the intentionally over-broad request that IA blocks.
