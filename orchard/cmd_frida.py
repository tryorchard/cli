"""`orchard frida …` — manage frida-server and run frida scripts on a device.

Every verb takes a sandbox selector (uuid / prefix / name / tag). `status` is a
GET; the rest POST the unified `/sandboxes/<uuid>/frida` endpoint with an
`action`. `inject` runs a script and prints the `send()`/`console` output it
collected.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import typer
import websockets

from . import wsbridge
from .context import cfg, client
from .output import console, emit, fail, ok, table
from .selector import SelectorError, resolve


app = typer.Typer(no_args_is_help=True,
                  help="Manage frida-server and run frida scripts on a device.")


def _frida(ctx: typer.Context, selector: str, *, get: bool = False, **body: object):
    """Resolve the selector, then GET or POST the /frida endpoint. Returns
    (instance, result)."""
    with client(ctx) as c:
        try:
            inst = resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))
        path = f"/sandboxes/{inst['uuid']}/frida"
        res = c.get(path) if get else c.post(path, json=body)
    return inst, res


def _status_lines(st: dict) -> None:
    table("frida", ["field", "value"],
          [[k, st.get(k)] for k in
           ("installed", "running", "version", "port", "listening", "connect_hint")])


def _print_messages(res: dict) -> None:
    """Render a verify/inject result: its messages, then a one-line verdict."""
    for m in res.get("messages") or []:
        console.print(m if isinstance(m, str) else json.dumps(m))
    verdict = "ok" if res.get("ok") else f"failed at {res.get('stage', '?')}"
    detail = res.get("detail")
    console.print(f"[dim]{verdict}{': ' + detail if detail else ''}[/dim]")


@app.command()
def status(ctx: typer.Context, selector: str) -> None:
    """Report frida-server state on the device."""
    _, res = _frida(ctx, selector, get=True)
    emit(cfg(ctx), res) if cfg(ctx).json else _status_lines(res)


@app.command()
def install(ctx: typer.Context, selector: str) -> None:
    """Install frida-server and start it (slow: it pulls packages)."""
    inst, res = _frida(ctx, selector, action="install")
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"frida install → {inst.get('name')}")


@app.command()
def start(ctx: typer.Context, selector: str) -> None:
    """Start frida-server."""
    inst, res = _frida(ctx, selector, action="start")
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"frida start → {inst.get('name')}")


@app.command()
def stop(ctx: typer.Context, selector: str) -> None:
    """Stop frida-server."""
    inst, res = _frida(ctx, selector, action="stop")
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"frida stop → {inst.get('name')}")


@app.command()
def verify(ctx: typer.Context, selector: str,
           process: str = typer.Option(None, "--process", "-p",
                                        help="Process to attach to (default: a busy one).")) -> None:
    """Prove frida works by attaching and tracing a process."""
    _, res = _frida(ctx, selector, action="verify", process=process)
    emit(cfg(ctx), res) if cfg(ctx).json else _print_messages(res)


@app.command()
def inject(ctx: typer.Context, selector: str,
           script: str = typer.Argument(..., help="Path to a .js script, or '-' for stdin."),
           process: str = typer.Option(..., "--process", "-p",
                                        help="Target process (an app package or label)."),
           timeout: float = typer.Option(6.0, "--timeout", "-t",
                                          help="Seconds to run the script (1-30).")) -> None:
    """Run a frida script against a process, then print its output. Android only."""
    source = sys.stdin.read() if script == "-" else Path(script).read_text()
    _, res = _frida(ctx, selector, action="inject", script=source,
                    process=process, timeout=timeout)
    emit(cfg(ctx), res) if cfg(ctx).json else _print_messages(res)


def _render_frame(frame: object) -> None:
    """Print one live frida frame. Shapes: send/log/error/orchard."""
    if not isinstance(frame, dict):
        console.print(str(frame), markup=False, highlight=False)
        return
    kind = frame.get("type")
    if kind == "send":
        payload = frame.get("payload")
        console.print(payload if isinstance(payload, str) else json.dumps(payload),
                      markup=False, highlight=False)
    elif kind == "log":
        console.print(f"[dim]log/{frame.get('level', 'info')}[/dim] {frame.get('payload', '')}")
    elif kind == "error":
        detail = frame.get("payload") or frame.get("description") or frame
        console.print(f"[red]error:[/red] {detail}")
        if frame.get("stack"):
            console.print(str(frame["stack"]), markup=False, highlight=False)
    elif kind == "orchard":
        console.print(f"[dim]{frame.get('payload', '')}[/dim]")
    else:
        console.print(json.dumps(frame), markup=False, highlight=False)


@app.command()
def stream(ctx: typer.Context, selector: str,
           script: str = typer.Argument(..., help="Path to a .js script, or '-' for stdin."),
           process: str = typer.Option(..., "--process", "-p",
                                        help="Target process (an app package or label)."),
           timeout: float = typer.Option(0.0, "--timeout", "-t",
                                          help="Seconds to run (0 = until Ctrl-C).")) -> None:
    """Run a frida script and stream its output live, until Ctrl-C. Android only."""
    source = sys.stdin.read() if script == "-" else Path(script).read_text()
    with client(ctx) as c:
        try:
            inst = resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))
    conf = cfg(ctx)

    async def run() -> None:
        url = wsbridge.ws_url(conf, inst["uuid"], "frida/stream",
                              process=process, timeout=timeout)
        async with wsbridge.connect(url) as ws:
            await ws.send(source)              # the script is the first frame
            try:
                async for raw in ws:
                    try:
                        frame = json.loads(raw)
                    except (ValueError, TypeError):
                        console.print(str(raw), markup=False, highlight=False)
                        continue
                    print(json.dumps(frame)) if conf.json else _render_frame(frame)
            except websockets.ConnectionClosed:
                pass                            # server closed the stream (timeout/done/refused)

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
