# Demo-repo verification agent

Read-only consumer that validates `.iapkt` packets and maps them to app folders.

## Commands

```bash
python3 -m agent.verify
python3 -m agent.verify --extended   # cross-check with inferenceatlas-agent-demo
python3 -m unittest discover -s tests
```

## Outputs

- `agent/output/verify_report.json`
- `agent/output/verify_report.md`

## Safety

The verify agent never grants tool access, never approves requests, and never
mutates packet files.
