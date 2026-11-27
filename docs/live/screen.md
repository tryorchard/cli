# `orchard ui` — live screen

One command opens the device's live, interactive screen, auto-picking the viewer
for the platform. The CLI bridges the right channel to a local port and launches
the matching viewer, falling back to printing the address if the viewer isn't
installed (see [Installation](../install.md)).

```bash
orchard ui my-pixel
```

| Platform | What `ui` does |
|---|---|
| Android | bridges adb to a local port and launches `scrcpy` (full video + input) |
| iOS VM (vphone) | bridges the guest's RFB (VNC) server and opens a VNC viewer (password shown) |
| anything else | saves and opens a one-shot screenshot |

## WebRTC / browser

```bash
orchard ui my-pixel --webrtc
```

Prints the control-plane WebRTC signaling URL and, if it can find the standalone
player (the `orchard_agent` package, or `ORCHARD_WEBRTC_PLAYER`), opens it in your
browser with the URL prefilled. WebRTC's media peer is the browser, so the CLI
hands off the URL rather than decoding frames itself; the Orchard console's screen
panel is the other way to watch it.

> `orchard screen` is a hidden, deprecated alias for `orchard ui`. The old
> device-specific `orchard scrcpy` / `orchard vnc` commands were removed in favour
> of this one generic command.
