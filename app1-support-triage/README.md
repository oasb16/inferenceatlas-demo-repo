# App 1 — Support Triage Agent

**Risk tier:** low  
**Owner:** Support Ops  
**Packet:** `ia-agent-access-support-triage-v0`

Mock support-triage workload that reads GitHub issues, summarizes named Slack
incident channels, and proposes draft Jira tickets. Customer incident context may
appear in mock data — all samples are synthetic.

## Mock surfaces

| System | Mock path | Real-time posture |
|--------|-----------|-------------------|
| GitHub | `mock_data/github_issues.json` | read issues — allowed after scope review |
| Slack | `mock_data/slack_incidents.json` | summarize channels — review required |
| Jira | `mock_data/jira_drafts.json` | draft tickets only — blocked until proof |

## Packet verdict (offline)

> Do not approve production tool access yet. Approve a scoped validation review
> before any production permission grant.

See `access_request.yml` and `ia/packets/.../ia-agent-access-support-triage-v0.iapkt`.
