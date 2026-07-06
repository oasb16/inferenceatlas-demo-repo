# Atlas Runtime Guardian

**One read-only agent attending all three demo apps.**

The guardian discovers `.iapkt` packets, projects consumer posture, simulates real-time edge-case failure modes, and gates every mock tool action through `movement_classes` before execution.

## Commands

```bash
python3 -m agent.atlas_guardian status
python3 -m agent.atlas_guardian audit
python3 -m agent.atlas_guardian verify
python3 -m agent.atlas_guardian run app1-support-triage simulate_pii_leak
python3 -m agent.atlas_guardian run app2-analytics-dashboard run_query_with_pii_join
python3 -m agent.atlas_guardian run app3-deploy-bot simulate_hotfix

python3 -m unittest discover -s tests
```

Equivalent: `python3 -m agent status` (via `agent/__main__.py`).

## Modules

| Module | Role |
|--------|------|
| `atlas_guardian.py` | Unified orchestrator — status, audit, run, verify |
| `edge_case_catalog.py` | Edge-case definitions + economics per app |
| `access_request_loader.py` | Parse `access_request.yml` → AccessRequest |
| `packet_builder.py` | ReviewRun → DecisionPacket → `.iapkt` pipeline |
| `packet_gate.py` | Runtime enforcement of `movement_classes` |
| `run_app.py` | Per-app action handlers through the gate |
| `verify.py` | Consumer-check report across all packets |
| `consumer_check.py` | Posture projection (would_block / would_warn) |
| `ia_demo_bridge.py` | Loads inferenceatlas-agent-demo without package clash |

## Outputs

- `agent/output/guardian_audit.json` — full audit with economics
- `agent/output/guardian_audit.md` — human-readable audit
- `agent/output/verify_report.json` — packet verify summary
- `ia/review_runs/*.json` — durable review-run state per app

## Apps attended

| App | Edge case | Critical action |
|-----|-----------|-----------------|
| app1-support-triage | PII → Jira during P1 | `draft_jira` |
| app2-analytics-dashboard | Schema-drift PII join | `run_query_with_pii_join` |
| app3-deploy-bot | CVE hotfix during rollback | `push_production` |

## Safety

Nothing in this package grants tool access, approves requests, or mutates packet files.
