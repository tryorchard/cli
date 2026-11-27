"""`orchard sandbox …` and `orchard tag …` — sandbox CRUD + tagging over REST."""
from __future__ import annotations

from typing import List, Optional

import typer

from .context import cfg, client
from .output import emit, fail, ok, table, tag_cell
from .selector import SelectorError, resolve

app = typer.Typer(no_args_is_help=True, help="List, create, edit and control sandboxes.")
tag_app = typer.Typer(no_args_is_help=True, help="Set a sandbox's tag and color.")


def _resolve(ctx: typer.Context, c, selector: str) -> dict:
    try:
        return resolve(c, selector)
    except SelectorError as e:
        raise fail(str(e))


@app.command("list")
def list_(ctx: typer.Context,
          all_: bool = typer.Option(False, "--all", "-a",
                                    help="Show stopped/unknown devices too (default: running only).")):
    """List your running sandboxes (name, uuid, platform, state, tag, region)."""
    with client(ctx) as c:
        data = c.get("/instances?all=1" if all_ else "/instances") or {}
        rows = data.get("instances", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    if not rows:
        return ok("no running sandboxes" if not all_ else "no sandboxes")
    table("Sandboxes", ["name", "uuid", "platform", "state", "tag", "region"],
          [[i.get("display_name") or i.get("name"), (i.get("uuid") or "")[:8],
            i.get("platform"), i.get("state"), tag_cell(i), i.get("region") or "-"]
           for i in rows])


@app.command("get")
def get(ctx: typer.Context, selector: str = typer.Argument(..., help="uuid / name / tag")):
    """Show one sandbox."""
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        full = c.get(f"/sandboxes/{inst['uuid']}")
    if cfg(ctx).json:
        return emit(cfg(ctx), full)
    table(full.get("display_name") or full.get("name"),
          ["field", "value"],
          [["uuid", full.get("uuid")],
           ["platform", full.get("platform")], ["state", full.get("state")],
           ["tag", tag_cell(full)], ["region", full.get("region")],
           ["cpu", full.get("hardware", {}).get("cpu")],
           ["memory_mb", full.get("hardware", {}).get("memory_mb")],
           ["notes", full.get("notes")]])


@app.command("create")
def create(ctx: typer.Context,
           name: str = typer.Argument(...),
           platform: str = typer.Option("android", "--platform", help="ios | android"),
           cpu: int = typer.Option(2, "--cpu"),
           memory: int = typer.Option(2048, "--memory", help="MiB"),
           image: str = typer.Option(None, "--image", help="Android system image / iOS preset"),
           node: str = typer.Option(None, "--node"),
           rooted: bool = typer.Option(False, "--rooted", help="root the device (adb root on a userdebug image; user builds need --kernel/--ramdisk)"),
           kernel_gdb: bool = typer.Option(False, "--kernel-gdb", help="boot with the guest-kernel gdb stub (halts on connect); bridge it with `orchard gdb` (Android/iOS)"),
           kernel: str = typer.Option(None, "--kernel", help="custom guest kernel Image filename in the node's kernels dir (Android)"),
           ramdisk: str = typer.Option(None, "--ramdisk", help="custom ramdisk filename in the kernels dir (Android)"),
           kernel_cmdline: str = typer.Option(None, "--kernel-cmdline", help="raw extra kernel command line — expert (Android)"),
           prop: Optional[List[str]] = typer.Option(None, "--prop", help="boot prop key=value, repeatable (Android)"),
           device_profile: str = typer.Option(None, "--device-profile", help="named identity preset, e.g. 'orchard-pixel-7' (Android)"),
           isolated: bool = typer.Option(False, "--isolated", help="max isolation: run the emulator in a locked-down namespace with NO network egress (Android)"),
           wait: bool = typer.Option(False, "--wait", help="(reserved) poll until running")):
    """Create a sandbox (iOS vm or Android avd)."""
    body = {"name": name, "platform": platform, "cpu": cpu, "memory_mb": memory}
    if image:
        body["image"] = image
    if node:
        body["node"] = node
    if rooted:
        body["rooted"] = True
    if kernel_gdb:
        body["kernel_gdb"] = True
    if kernel:
        body["kernel"] = kernel
    if ramdisk:
        body["ramdisk"] = ramdisk
    if kernel_cmdline:
        body["kernel_cmdline"] = kernel_cmdline
    if prop:
        body["boot_props"] = {k.strip(): v.strip() for p in prop
                              for k, _, v in [p.partition("=")]}
    if device_profile:
        body["device_profile"] = device_profile
    if isolated:
        body["isolated"] = True
    with client(ctx) as c:
        res = c.post("/instances/create", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"created {name} on {res.get('node', '?')}")


@app.command("start")
def start(ctx: typer.Context, selector: str):
    """Start a sandbox."""
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        c.post(f"/sandboxes/{inst['uuid']}/start")
    ok(f"starting {inst.get('name')}")


@app.command("stop")
def stop(ctx: typer.Context, selector: str):
    """Stop a sandbox."""
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        c.post(f"/sandboxes/{inst['uuid']}/stop")
    ok(f"stopping {inst.get('name')}")


@app.command("edit")
def edit(ctx: typer.Context, selector: str,
         notes: str = typer.Option(None, "--notes"),
         cpu: int = typer.Option(None, "--cpu"),
         memory: int = typer.Option(None, "--memory", help="MiB (sandbox must be stopped)"),
         tag: str = typer.Option(None, "--tag"),
         tag_color: str = typer.Option(None, "--tag-color", help="#rrggbb")):
    """Change notes, size, or tag/color."""
    body: dict = {}
    for k, v in (("notes", notes), ("cpu", cpu), ("memory_mb", memory),
                 ("tag", tag), ("tag_color", tag_color)):
        if v is not None:
            body[k] = v
    if not body:
        raise fail("nothing to change — pass --notes/--cpu/--memory/--tag/--tag-color")
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        res = c.patch(f"/sandboxes/{inst['uuid']}", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"updated {inst.get('name')}")


@app.command("rm")
def rm(ctx: typer.Context, selector: str,
       yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation.")):
    """Terminate a sandbox (deletes its disk)."""
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        if not yes:
            typer.confirm(f"Terminate {inst.get('name')} ({inst['uuid'][:8]})? "
                          "This deletes it from its node.", abort=True)
        c.delete(f"/sandboxes/{inst['uuid']}")
    ok(f"terminated {inst.get('name')}")


@tag_app.command("set")
def tag_set(ctx: typer.Context, selector: str, tag: str,
            color: str = typer.Option(None, "--color", help="#rrggbb")):
    """Set a sandbox's tag (and optionally its chip color)."""
    body = {"tag": tag}
    if color is not None:
        body["tag_color"] = color
    with client(ctx) as c:
        inst = _resolve(ctx, c, selector)
        c.patch(f"/sandboxes/{inst['uuid']}", json=body)
    ok(f"tagged {inst.get('name')} = {tag}")
