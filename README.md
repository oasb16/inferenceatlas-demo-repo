# InferenceAtlas Demo Use-Case Repo

**One agent. Three real-time edge cases. Packet-before-action.**

This repo demonstrates what [InferenceAtlas v1](https://github.com/jayeshsuyal/InferenceAtlas-v1) does in production: turn messy agent access intent into **portable `.iapkt` guardrails** before any tool runs.

| App | Edge case | Exposure if un-guarded |
|-----|-----------|------------------------|
| [app1-support-triage](app1-support-triage/) | PII exfil via Jira draft during P1 incident | **$800k–$4.5M** |
| [app2-analytics-dashboard](app2-analytics-dashboard/) | Schema-drift PII join in “read-only” query | **$2M–$12M** |
| [app3-deploy-bot](app3-deploy-bot/) | CVE hotfix bypasses CI during rollback | **$1.5M–$8M** |

**Combined illustrative exposure: $4.3M–$24.5M** — prevented by correct packets, not by hoping the agent behaves.

---

## Architecture

```text
                    Atlas Runtime Guardian (1 agent)
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
  app1-support-triage   app2-analytics    app3-deploy-bot
         │                    │                    │
         └──────────── access_request.yml ──────────┘
                              │
                    ReviewRun → .iapkt packet
                              │
                    movement_classes gate
                              │
                    mock tool action (or block)
```

Each app declares access in `access_request.yml`. InferenceAtlas materializes a deterministic `.iapkt` under `ia/packets/`. The **Atlas Runtime Guardian** discovers all three packets and gates every action through `movement_classes`.

---

## Quick start

```bash
# 1. Build packets (requires inferenceatlas-agent-demo sibling, or use committed .iapkt)
python3 scripts/build_packets.py

# 2. Guardian status — one agent, three apps
python3 -m agent.atlas_guardian status

# 3. Full audit with economics + gate simulation
python3 -m agent.atlas_guardian audit

# 4. Run edge-case simulations through the packet gate
python3 -m agent.atlas_guardian run app1-support-triage simulate_pii_leak
python3 -m agent.atlas_guardian run app2-analytics-dashboard run_query_with_pii_join
python3 -m agent.atlas_guardian run app3-deploy-bot simulate_hotfix

# 5. Verify all packets (consumer check)
python3 -m agent.atlas_guardian verify
```

Or use the shell wrapper:

```bash
./scripts/run_verify.sh
```

---

## Atlas Runtime Guardian

**Single agent attending all apps** — `agent/atlas_guardian.py`

| Command | Purpose |
|---------|---------|
| `status` | Posture snapshot per app + critical action bucket |
| `audit` | Consumer checks + edge-case economics → `agent/output/guardian_audit.json` |
| `run <app> <action>` | Gated action with exposure context |
| `verify` | Packet integrity + consumer posture (all apps) |

Legacy entrypoints still work: `python3 -m agent.verify`, `python3 -m agent.run_app`.

---

## Real pipeline (not hand-waved)

For each app:

1. Load `app*/access_request.yml`
2. Build structured `AccessRequest` + raw request text
3. Evaluate deterministic rules → `DecisionPacket`
4. Classify movement → `allowed` / `review_required` / `blocked`
5. Record `ReviewRun` → materialize `.iapkt`
6. Publish to `ia/packets/oasb16_inferenceatlas-demo-repo/*.iapkt`
7. Trace under `ia/review_runs/`

At runtime, **nothing self-approves**. Apps call `PacketGate`; the guardian orchestrates.

---

## Safety invariants

- No autonomous approval
- No production permission grant
- No external writes
- Guardian and app runners are read-only with respect to packets
- Human approval required for `review_required` movement

---

## Related repos

- [inferenceatlas-agent-demo](https://github.com/jayeshsuyal/inferenceatlas-agent-demo) — review-run + `.iapkt` contracts
- [InferenceAtlas-v1](https://github.com/jayeshsuyal/InferenceAtlas-v1) — packet console, VC demo at `/app/demo/packet-lifecycle`
- This repo: [oasb16/inferenceatlas-demo-repo](https://github.com/oasb16/inferenceatlas-demo-repo)
