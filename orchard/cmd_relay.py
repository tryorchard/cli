"""`orchard relay …` — physical device relays that mint attestation / Play Integrity.

A device relay is a genuine phone holding an outbound socket to the control plane;
emulators relay their keymint attestation / integrity-token requests to it (DroidGuard
runs on the real device). These commands verify a device is connected and relaying.
"""
from __future__ import annotations

import typer

from .context import cfg, client
from .output import emit, fail, ok, table

app = typer.Typer(no_args_is_help=True,
                  help="Physical device relays: list connected phones and test attestation/integrity relaying.")


def _devices(c) -> list[dict]:
    return (c.get("/nodes/relay/devices") or {}).get("devices", [])


def _find(c, device: str) -> dict:
    devs = _devices(c)
    m = next((d for d in devs if device in (d["name"], str(d["id"]))), None)
    if not m:
        raise fail(f"no relay device {device!r} (have: {', '.join(d['name'] for d in devs) or 'none'})")
    return m


@app.command("devices")
def devices(ctx: typer.Context):
    """List physical device-relay nodes with live connection + capability status."""
    with client(ctx) as c:
        devs = _devices(c)
    if cfg(ctx).json:
        return emit(cfg(ctx), {"devices": devs})
    table("Relay devices", ["NAME", "CONNECTED", "CAPABILITIES", "STATE"],
          [[d["name"], "yes" if d["connected"] else "no",
            ", ".join(d.get("capabilities") or []) or "-", d.get("state", "")] for d in devs])


@app.command("enroll-token")
def enroll_token(ctx: typer.Context,
                 name: str = typer.Option("", "--name", help="optional label for the token")):
    """Mint a single-use token to enrol a phone into your org (install the app, paste it)."""
    with client(ctx) as c:
        res = c.post("/nodes/relay/enroll-token", json={"name": name}) or {}
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"enrollment token (shown once, single-use):\n  {res.get('token', '')}"
       + (f"\n  expires {res.get('expires_at')}" if res.get("expires_at") else ""))


@app.command("test")
def test(ctx: typer.Context,
         device: str = typer.Argument(..., help="device relay node name or id")):
    """Force a relay round-trip to a connected device and report if it relays properly."""
    with client(ctx) as c:
        m = _find(c, device)
        res = c.post(f"/nodes/{m['id']}/relay/test") or {}
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    if res.get("ok"):
        lat = res.get("latency_ms")
        ok(f"{m['name']}: relay OK" + (f" — {lat} ms round-trip" if lat is not None else ""))
    else:
        raise fail(f"{m['name']}: relay not working — {res.get('detail')}")
