"""`orchard record …` — capture, list, replay and export device action recordings.

Every verb takes a sandbox device (uuid / prefix / name / tag) and talks to the
`/sandboxes/<uuid>/recording(s)` REST endpoints. A recording's meta is
`{id,kind,key,status,started,duration,actions,video,video_bytes}`.
"""
from __future__ import annotations

from pathlib import Path

import typer

from .context import cfg, client
from .output import console, emit, fail, ok, table, transfer_progress
from .selector import SelectorError, resolve

app = typer.Typer(no_args_is_help=True,
                  help="Record, list, replay and download device action recordings.")


def _resolve(c, device: str) -> dict:
    try:
        return resolve(c, device)
    except SelectorError as e:
        raise fail(str(e))


def _meta_table(m: dict) -> None:
    table(f"recording {m.get('id')}", ["field", "value"],
          [[k, m.get(k)] for k in
           ("id", "kind", "status", "started", "duration", "actions", "video_bytes")])


@app.command()
def start(ctx: typer.Context, device: str) -> None:
    """Start recording actions on a device."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        m = c.post(f"/sandboxes/{inst['uuid']}/recording/start")
    if cfg(ctx).json:
        return emit(cfg(ctx), m)
    ok(f"recording {m.get('id')} → {m.get('status')}")


@app.command()
def stop(ctx: typer.Context, device: str) -> None:
    """Stop the active recording and show its meta."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        m = c.post(f"/sandboxes/{inst['uuid']}/recording/stop")
    if cfg(ctx).json:
        return emit(cfg(ctx), m)
    _meta_table(m)


@app.command("list")
def list_(ctx: typer.Context, device: str) -> None:
    """List a device's recordings."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        data = c.get(f"/sandboxes/{inst['uuid']}/recordings") or {}
    rows = data.get("recordings", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    if not rows:
        return ok("no recordings")
    table("Recordings", ["id", "status", "actions", "video_bytes", "duration"],
          [[m.get("id"), m.get("status"), m.get("actions"),
            m.get("video_bytes"), m.get("duration")] for m in rows])


@app.command()
def actions(ctx: typer.Context, device: str, rid: str) -> None:
    """Print a recording's action log."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        data = c.get(f"/sandboxes/{inst['uuid']}/recordings/{rid}/actions") or {}
    if cfg(ctx).json:
        return emit(cfg(ctx), data)
    acts = data.get("actions") or []
    console.print(f"[dim]{len(acts)} actions[/dim]")
    for a in acts:
        console.print_json(data=a) if isinstance(a, (dict, list)) else console.print(str(a))


@app.command()
def download(ctx: typer.Context, device: str, rid: str,
             out: Path = typer.Option(None, "--out", "-o",
                                       help="Output file (default <rid>.mp4).")) -> None:
    """Download a recording's mp4 video."""
    dest = out or Path(f"{rid}.mp4")
    with client(ctx) as c:
        inst = _resolve(c, device)
        with transfer_progress(f"downloading {dest.name}", None) as adv:
            n = c.stream_to_file(f"/sandboxes/{inst['uuid']}/recordings/{rid}/video", dest,
                                 progress=adv)
    ok(f"wrote {dest} ({n} bytes)")


@app.command()
def replay(ctx: typer.Context, device: str, rid: str,
           speed: float = typer.Option(1.0, "--speed", help="Replay speed multiplier.")) -> None:
    """Replay a recording's actions on the device."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        res = c.post(f"/sandboxes/{inst['uuid']}/recordings/{rid}/replay",
                     params={"speed": speed})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"replayed {res.get('replayed')}/{res.get('of')}")


@app.command("rm")
def rm(ctx: typer.Context, device: str, rid: str) -> None:
    """Delete a recording."""
    with client(ctx) as c:
        inst = _resolve(c, device)
        c.delete(f"/sandboxes/{inst['uuid']}/recordings/{rid}")
    ok(f"deleted {rid}")
