# `orchard sandbox` & `orchard tag`

The core of the CLI. Every per-device command takes a **selector**, resolved in
order: exact uuid → uuid prefix → exact name → tag. An ambiguous selector (a tag
matching several devices) errors and lists the matches.

## List

```bash
orchard sandbox list            # Rich table: name, uuid, provider, state, tag, node
orchard --json sandbox list     # machine-readable
```

## Inspect

```bash
orchard sandbox get my-pixel
```

## Create

```bash
orchard sandbox create ci-pixel \
  --platform android \
  --image "system-images;android-35;google_apis;x86_64" \
  --cpu 4 --memory 4096
```

Flags: `--platform ios|android`, `--cpu`, `--memory` (MiB), `--image`, `--node`.

## Start / stop / terminate

```bash
orchard sandbox start my-pixel
orchard sandbox stop  my-pixel
orchard sandbox rm    my-pixel        # terminate (deletes the disk); add --yes to skip the prompt
```

## Edit

```bash
orchard sandbox edit my-pixel --notes "under test" --cpu 8 --memory 8192
```

`--cpu`/`--memory` require the device stopped and are re-checked against your org
quota; `--notes`, `--tag`, `--tag-color` work any time.

## Tag

A shortcut for the tag + colour that identify a device in the console:

```bash
orchard tag set my-pixel payments --color "#22c55e"
```

Tags are also selectors, so `orchard sandbox get payments` works once one device
carries that tag (and a [tag-scoped key](keys.md) follows it automatically).
