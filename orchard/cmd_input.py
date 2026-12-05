"""`orchard input …` — programmatic touch/click/swipe/key/text on a device.

Every verb takes a sandbox device (uuid / prefix / name / tag) and POSTs the
unified control endpoint.
"""
from __future__ import annotations

import typer

from .context import cfg, client
from .output import emit, fail, ok
from .selector import SelectorError, resolve

app = typer.Typer(no_args_is_help=True, help="Touch, swipe, type and press keys on a device.")


def _control(ctx: typer.Context, device: str, action: str, **params: object) -> None:
    with client(ctx) as c:
        try:
            inst = resolve(c, device)
        except SelectorError as e:
            raise fail(str(e))
        res = c.post(f"/sandboxes/{inst['uuid']}/control", json={"action": action, **params})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"{action} → {inst.get('name')}")


@app.command()
def tap(ctx: typer.Context, device: str, x: int, y: int) -> None:
    """Tap (click) at pixel coordinates X Y."""
    _control(ctx, device, "tap", x=x, y=y)


@app.command()
def swipe(ctx: typer.Context, device: str, x1: int, y1: int, x2: int, y2: int,
          ms: int = typer.Option(300, "--ms", help="Duration in milliseconds.")) -> None:
    """Swipe/drag from X1 Y1 to X2 Y2."""
    _control(ctx, device, "swipe", x1=x1, y1=y1, x2=x2, y2=y2, ms=ms)


@app.command()
def key(ctx: typer.Context, device: str, name: str) -> None:
    """Press a key: home, back, recents, power, volup, voldown, enter, …"""
    _control(ctx, device, "key", name=name)


@app.command()
def text(ctx: typer.Context, device: str, text: str) -> None:
    """Type TEXT into the focused field."""
    _control(ctx, device, "text", text=text)


@app.command("tap-text")
def tap_text(ctx: typer.Context, device: str, text: str) -> None:
    """Find an on-screen element whose label matches TEXT and tap it."""
    _control(ctx, device, "tap_text", text=text)


@app.command()
def launch(ctx: typer.Context, device: str, package: str) -> None:
    """Launch an app by package id (Android) / bundle id (iOS)."""
    _control(ctx, device, "launch", app=package)


@app.command("launch-intent")
def launch_intent(ctx: typer.Context, device: str, package: str, component: str,
                  action: str = typer.Option(None, "--action", "-a", help="Intent action."),
                  data: str = typer.Option(None, "--data", "-d", help="Intent data URI."),
                  extra: list[str] = typer.Option(None, "--extra", "-e",
                                                   help="String extra KEY=VALUE (repeatable).")) -> None:
    """Start an exported activity COMPONENT in PACKAGE (Android only).

    COMPONENT may be a relative class (.MainActivity) or a full class name. The
    activity must be exported, or the device refuses the launch.
    """
    extras = {}
    for item in extra or []:
        key, sep, val = item.partition("=")
        if not sep:
            raise fail(f"--extra must be KEY=VALUE, got {item!r}")
        extras[key] = val
    params: dict[str, object] = {"package": package, "component": component}
    if action:
        params["intent_action"] = action
    if data:
        params["data"] = data
    if extras:
        params["extras"] = extras
    _control(ctx, device, "launch_intent", **params)
