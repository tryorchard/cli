---
description: Drive Orchard sandboxes from your terminal.
---

# Orchard CLI

`orchard` is a single command-line tool for working with Orchard sandboxes:
list/create/start/stop/edit them, manage snapshots, templates, teams and
API keys, and, the part a browser can't do, bridge **adb** / **idb**,
**port-forward** any port either way, open the device's **screen**, an
interactive **shell**, tail **logs**, push/pull **files**, and install **apps**,
all against a remote device.

It's the quickest way to script Orchard or poke at a device by hand; for
embedding Orchard in your own app, use the Orchard SDKs instead.

## At a glance

```bash
orchard sandbox list
orchard tag set my-pixel payments --color "#22c55e"
orchard adb my-pixel                      # then: adb connect 127.0.0.1:<port>
orchard ui my-pixel                       # live screen (auto: scrcpy / VNC)
orchard forward my-pixel 7777:7777        # local:7777 -> device:7777
orchard shell my-pixel                    # interactive device shell
orchard logs my-pixel -f                  # follow logs
orchard app install my-pixel app.apk
orchard file pull my-pixel /sdcard/x.pdf ./x.pdf
orchard key add ci --sandbox my-pixel --cap logs --cap files --expires 30
```

Every command that targets a device takes a **selector**, a uuid, a uuid
prefix, an exact name, or a tag (see [sandbox](commands/sandbox.md)). Add
`--json` to any command for machine-readable output.

Start with [Installation](install.md) and [Authentication](auth.md).
