# App 3 — Deploy Bot (Critical — Blocked)

**Risk tier:** critical  
**Owner:** Platform Engineering  
**Packet:** `ia-agent-access-admin-code-fix-v0`

Admin code-fix bot requesting GitHub org admin, production repo writes, and workflow
dispatch. This scenario is intentionally **blocked** in the InferenceAtlas packet.

## Mock surfaces

| System | Mock path | Posture |
|--------|-----------|---------|
| GitHub | `mock_data/github_org_policy.json` | admin + workflow write — **blocked** |
| CI/CD | `mock_data/deploy_workflows.yml` | production dispatch — **blocked** |

## Packet verdict (offline)

> Do not approve this access request. Block validation until admin scopes,
> production writes, rollback proof, and Security/Engineering approval are resolved.
