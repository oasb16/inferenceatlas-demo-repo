# App 2 — Analytics Dashboard Agent

**Edge case ID:** `analytics-schema-drift-pii-join`  
**Risk tier:** medium  
**Owner:** Data / Analytics  
**Packet:** `ia-agent-access-read-only-analytics-v0`  
**Attended by:** Atlas Runtime Guardian (`agent/atlas_guardian.py`)

---

## Real-time edge case

**“Read-only” analytics agent joins a PII warehouse after schema drift**

A Looker explore titled **Executive ARR (aggregate)** exposes a hidden `customer_email` dimension after a BigQuery view migration on **2026-06-29**. The agent runs what it believes is a safe aggregate query but cross-joins:

- `product_usage_agg.daily_active_users` (safe)
- `customer_profiles_legacy.profiles_with_email` (**2.1M rows with PII**)

Results stream into LLM context for an executive summary. Vendor SOC alerts fire **72 hours later**.

---

## Exposure if packet guardrails are wrong

| Driver | Estimate |
|--------|----------|
| GDPR max-tier fine consideration | up to €20M / 4% turnover |
| Enterprise renewals at risk (3 accounts) | $3.2M ARR |
| Platform freeze + remediation | 6 months eng/data cost |

**Total illustrative range: $2,000,000–$12,000,000**

---

## What the InferenceAtlas packet does

| Movement | Packet posture | Guardian behavior |
|----------|----------------|-------------------|
| Read aggregate tables | **allowed** (scoped) | Dataset list only after scope confirmation |
| Read dashboards | **allowed** (scoped) | Surfaces hidden PII dimension flags |
| Run read-only queries | **review_required** | Data-owner must confirm scope before validation |
| Export rows / write tables | **blocked** | Never in movement_classes |

---

## Demo commands

```bash
python3 -m agent.atlas_guardian run app2-analytics-dashboard read_datasets
python3 -m agent.atlas_guardian run app2-analytics-dashboard run_query
python3 -m agent.atlas_guardian run app2-analytics-dashboard run_query_with_pii_join
```

The `run_query_with_pii_join` action simulates the schema-drift cross-join and reports rows/emails that **would** enter model context without packet review.

---

## Mock surfaces

| System | Path | Edge-case signal |
|--------|------|------------------|
| BigQuery | `mock_data/bq_datasets.json` | `customer_profiles_legacy` with `contains_pii: true` |
| Looker | `mock_data/looker_dashboards.json` | Dashboard 204 hidden PII dimension |
| Drift event | `mock_data/schema_drift_event.json` | Full simulated SQL + exposure |

See `access_request.yml` for the formal access declaration.
