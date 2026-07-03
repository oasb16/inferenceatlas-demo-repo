# InferenceAtlas Demo Use-Case Repo

Ideal multi-app workspace for demonstrating **packet-before-action** governance.
Each application folder carries a mock workload; InferenceAtlas v1 publishes a
portable `.iapkt` packet under `ia/packets/`. The repo-local **agent** reads those
packets and reports what movement is allowed, review-required, or blocked — without
granting access or mutating production state.

## Layout

```text
app1-support-triage/     Low-risk support triage agent (GitHub, Slack, Jira read)
app2-analytics-dashboard/ Medium-risk read-only analytics (BigQuery, Looker)
app3-deploy-bot/         Critical-risk deploy bot (blocked admin/production writes)
agent/                   Consumer verification agent (reads .iapkt, never approves)
ia/packets/              Portable InferenceAtlas packets bound to this repo
scripts/                 Packet build + local verify helpers
```

## Quick start (no API keys)

```bash
# 1. Build or refresh .iapkt packets from InferenceAtlas agent-demo scenarios
python3 scripts/build_packets.py

# 2. Run the local verification agent
python3 -m agent.verify

# 3. Optional: run against inferenceatlas-agent-demo harness
INFERENCEATLAS_AGENT_DEMO=../inferenceatlas-agent-demo python3 -m agent.verify --extended
```

## How it works

1. **InferenceAtlas v1** (or the public agent-demo harness) evaluates each app's
   `access_request.yml` and materializes a deterministic decision packet.
2. Packets are published to `ia/packets/oasb16_inferenceatlas-demo-repo/*.iapkt`
   with `content_hash`, obligation graph, and movement classes.
3. The **verify agent** discovers packets, validates integrity, maps them to app
   folders, and emits a consumer-check report (`agent/output/verify_report.json`).

## Safety invariants

- No autonomous approval
- No production permission grant
- No external writes by default
- No packet state mutation from the verify agent
- Human approval remains required for any real tool access

## Related repos

- [inferenceatlas-agent-demo](https://github.com/jayeshsuyal/inferenceatlas-agent-demo) — public judge harness
- [InferenceAtlas-v1](https://github.com/oasb16/InferenceAtlas-v1) — packet console and consumer-check contracts
- This repo: `oasb16/inferenceatlas-demo-repo`
