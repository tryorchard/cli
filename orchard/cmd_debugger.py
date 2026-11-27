"""`orchard debugger …` — the on-device lldb (lldb-server + attach).

Every verb takes a sandbox selector (uuid / prefix / name / tag). `status` is a
GET; `install` and `start` POST the `/sandboxes/<uuid>/debugger` endpoint with
an `action`. `console` opens the interactive lldb stream. Needs a rootable image
for ptrace, so on Cuttlefish use a debug sandbox (the cuttlefish-debug image).
"""
from __future__ import annotations

import typer

from . import ptyshell
from .context import cfg, client
from .output import emit, fail, ok, table
from .selector import SelectorError, resolve


app = typer.Typer(no_args_is_help=True,
                  help="On-device lldb debugger (lldb-server + attach).")


def _debugger(ctx: typer.Context, selector: str, *, get: bool = False, **body: object):
    """Resolve the selector, then GET or POST the /debugger endpoint."""
    with client(ctx) as c:
        try:
            inst = resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))
        path = f"/sandboxes/{inst['uuid']}/debugger"
        res = c.get(path) if get else c.post(path, json=body)
    return inst, res


@app.command()
def status(ctx: typer.Context, selector: str) -> None:
    """Report lldb-server state on the device."""
    _, res = _debugger(ctx, selector, get=True)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    table("debugger", ["field", "value"],
          [[k, res.get(k)] for k in ("installed", "running", "port", "listening", "connect_hint")])


@app.command()
def install(ctx: typer.Context, selector: str) -> None:
    """Push lldb-server to the device (needs root) and start it."""
    inst, res = _debugger(ctx, selector, action="install")
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"lldb-server install → {inst.get('name')}")


@app.command()
def start(ctx: typer.Context, selector: str,
          process: str = typer.Option(None, "--process", "-p",
                                       help="Process to attach to on start.")) -> None:
    """Start lldb-server, optionally attached to a process."""
    inst, res = _debugger(ctx, selector, action="start", process=process)
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"lldb-server start → {inst.get('name')}")


@app.command()
def gdb(ctx: typer.Context, selector: str,
        process: str = typer.Option(..., "--process", "-p",
                                     help="Running app process (package) to attach gdb to.")) -> None:
    """Attach a gdbserver to an app for gdb/pwndbg (needs a rooted device + the app
    running). Then open the tunnel with `orchard gdb <selector>` and `target remote` it."""
    inst, res = _debugger(ctx, selector, action="gdb", process=process)
    if cfg(ctx).json:
        emit(cfg(ctx), res)
    else:
        ok(f"gdbserver attached to {process} (pid {res.get('pid')}) on {inst.get('name')}")
        print(f"  tunnel it:  orchard gdb {selector}")
        print(f"  then:       {res.get('connect', 'gdb-multiarch -ex \"target remote …\"')}")


@app.command("gdb-stop")
def gdb_stop(ctx: typer.Context, selector: str) -> None:
    """Detach gdb — stop the on-device gdbserver (the app resumes)."""
    inst, res = _debugger(ctx, selector, action="gdb-detach")
    emit(cfg(ctx), res) if cfg(ctx).json else ok(f"gdb detached → {inst.get('name')}")


@app.command()
def console(ctx: typer.Context, selector: str,
            process: str = typer.Option(None, "--process", "-p",
                                         help="Process to attach the console to.")) -> None:
    """Open an interactive lldb console attached to the device (Ctrl-D to exit)."""
    with client(ctx) as c:
        try:
            inst = resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))
    ptyshell.interactive_console(cfg(ctx), inst["uuid"], process)
