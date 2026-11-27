# `orchard key`, API keys

List, mint and revoke API keys, including **fine-grained scoped** keys safe to
hand to CI or a teammate.

```bash
orchard key list
orchard key revoke <id>
```

## Minting a scoped key

```bash
orchard key add ci \
  --sandbox my-pixel \          # limit to this sandbox (repeatable; resolved to a uuid)
  --tag payments \              # ...or any sandbox carrying this tag (now and future)
  --cap logs --cap files \      # capability subset (repeatable)
  --expires 30                  # days
```

The raw key is printed **once**, store it immediately (export as
`ORCHARD_API_KEY`). Omit all scope flags for a full org-wide key.

Scope is enforced live: an out-of-scope sandbox returns *not found*, and a
withheld capability is refused, see the SDK's scoped-API-keys guide
for the full capability list and semantics.
