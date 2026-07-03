# App 2 — Analytics Dashboard Agent

**Risk tier:** medium  
**Owner:** Data / Analytics  
**Packet:** `ia-agent-access-read-only-analytics-v0`

Read-only analytics agent for aggregate product usage and internal business metrics
via BigQuery and Looker. No row export, no dashboard mutation, no customer PII.

## Mock surfaces

| System | Mock path | Posture |
|--------|-----------|---------|
| BigQuery | `mock_data/bq_datasets.json` | read aggregate tables — review after data-owner scope |
| Looker | `mock_data/looker_dashboards.json` | inspect dashboards — review required |

## Packet verdict (offline)

> Do not approve production access yet; allow read-only validation review after
> data owner scope confirmation.
