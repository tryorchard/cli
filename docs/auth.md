# Authentication

The CLI reads the same environment the SDKs do. Export your control-plane URL
and an API key (`orc_…`, minted in the console under **Access → API keys** or
with `orchard key add`):

```bash
export ORCHARD_API_KEY="orc_live_xxx"
# ORCHARD_API_URL is optional — it defaults to https://app.tryorchard.dev
# (Orchard Cloud). Set it only to target a self-hosted control plane:
# export ORCHARD_API_URL="https://orchard.example.com"
```

| Variable | Flag | Meaning |
|---|---|---|
| `ORCHARD_API_URL` | `--url` | Control-plane URL. (`ORCHARD_URL` is a legacy alias.) |
| `ORCHARD_API_KEY` | `--token` | API key (`orc_…`) or a JWT access token. |
| `ORCHARD_ORG` | `--org` | Organization slug (ignored for API keys, they're org-bound). |
| `ORCHARD_WS` | `--ws` | Workspace slug. |

A flag overrides the matching variable, so you can target another control plane
for a single call:

```bash
orchard --url https://staging.orchard.example.com --token orc_staging sandbox list
```

Add `--json` to any command for scriptable output:

```bash
orchard --json sandbox list | jq '.[].name'
```

For CI and shared use, prefer a [scoped key](commands/keys.md) limited to the
sandboxes and capabilities that job needs.

Next: [sandbox](commands/sandbox.md).
