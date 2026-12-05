"""`orchard kernel …` — the node kernel store, live kernel params, and the
modular-kernel option catalog, over REST. Companions to the `--kernel*` flags on
`orchard sandbox create` and the `orchard gdb` bridge."""
from __future__ import annotations

from pathlib import Path

import typer

from .context import cfg, client
from .output import emit, fail, ok, table, transfer_progress
from .selector import SelectorError, resolve

app = typer.Typer(no_args_is_help=True,
                  help="Node kernel store, live kernel params, and the kernel option catalog.")


@app.command("set-params")
def set_params(ctx: typer.Context,
               device: str = typer.Argument(..., help="sandbox uuid / name / tag"),
               params: str = typer.Argument(..., help="extra guest-kernel command line (applied on next boot)")):
    """Set a sandbox's extra guest-kernel command-line params. Reboot to apply."""
    with client(ctx) as c:
        try:
            inst = resolve(c, device)
        except SelectorError as e:
            raise fail(str(e))
        res = c.post(f"/sandboxes/{inst['uuid']}/kernel", json={"params": params})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"kernel params set on {inst.get('name')} — reboot to apply")


@app.command("list")
def list_(ctx: typer.Context, node: str = typer.Argument(..., help="node name")):
    """List a node's kernel store (kernel / ramdisk / vmlinux files)."""
    with client(ctx) as c:
        data = c.get(f"/kernels/{node}") or {}
    rows = data.get("kernels", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), data)
    if not rows:
        return ok(f"no kernels on {node}")
    table(f"Kernels on {node}", ["name", "size"],
          [[k.get("name"), k.get("size")] for k in rows])


@app.command("upload")
def upload(ctx: typer.Context, node: str = typer.Argument(..., help="node name"),
           path: Path = typer.Argument(..., help="local kernel / ramdisk / vmlinux file (admin only)")):
    """Upload a kernel file into a node's store (usable as --kernel/--ramdisk at create)."""
    if not path.exists():
        raise fail(f"no such file: {path}")
    with client(ctx) as c:
        with transfer_progress(f"uploading {path.name} → {node}", path.stat().st_size) as adv:
            res = c.post_files(f"/kernels/{node}", files=[("file", path)],
                               timeout=1800.0, progress=adv)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"uploaded {res.get('name', path.name)} → {node} ({res.get('size', '?')} bytes)")


@app.command("download")
def download(ctx: typer.Context, node: str = typer.Argument(..., help="node name"),
             name: str = typer.Argument(..., help="kernel file name in the node's store"),
             out: Path = typer.Option(None, "--out", "-o", help="local destination (default: ./<name>)")):
    """Download a node kernel / vmlinux file (e.g. for local gdb symbols)."""
    dest = out or Path(name)
    with client(ctx) as c:
        with transfer_progress(f"downloading {name}", None) as adv:
            n = c.stream_to_file(f"/kernels/{node}/{name}", dest, progress=adv)
    ok(f"downloaded {name} → {dest} ({n} bytes)")


@app.command("catalog")
def catalog(ctx: typer.Context,
            platform: str = typer.Option("android", "--platform", help="android | ios")):
    """Show the modular-kernel option catalog (every create/live kernel toggle)."""
    with client(ctx) as c:
        data = c.get("/catalog/kernel", params={"platform": platform}) or {}
    opts = data.get("options", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), data)
    if not opts:
        return ok(f"no kernel options for {platform}")
    table(f"Kernel options ({platform})", ["id", "type", "stage", "default", "label"],
          [[o.get("id"), o.get("type"), o.get("stage"), o.get("default"), o.get("label")]
           for o in opts])
