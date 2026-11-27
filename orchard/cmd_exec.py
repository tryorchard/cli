"""Device execution + transfer: shell, logs, app install/list/uninstall,
file ls/push/pull."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import typer

from . import ptyshell, wsbridge
from .context import cfg, client
from .output import console, emit, fail, ok, table
from .selector import SelectorError, resolve

app_app = typer.Typer(no_args_is_help=True, help="Apps on the device (install/list/uninstall).")
file_app = typer.Typer(no_args_is_help=True, help="Files on the device (ls/push/pull).")


def register(app: typer.Typer) -> None:
    app.command("shell", help="Interactive shell on the device.")(shell)
    app.command("logs", help="Stream a sandbox's logs.")(logs)
    app.add_typer(app_app, name="app")
    app.add_typer(file_app, name="file")


def _resolve(ctx: typer.Context, selector: str) -> dict:
    with client(ctx) as c:
        try:
            return resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))


# -- shell ----------------------------------------------------------------
def shell(ctx: typer.Context, selector: str):
    inst = _resolve(ctx, selector)
    ptyshell.interactive_shell(cfg(ctx), inst["uuid"])


# -- logs -----------------------------------------------------------------
def logs(ctx: typer.Context, selector: str,
         follow: bool = typer.Option(True, "--follow/--no-follow", "-f",
                                     help="Keep streaming (Ctrl-C to stop).")):
    inst = _resolve(ctx, selector)
    c = cfg(ctx)

    async def stream() -> None:
        async with wsbridge.connect(wsbridge.ws_url(c, inst["uuid"], "logs")) as ws:
            async for raw in ws:
                try:
                    line = json.loads(raw)
                    console.print(line.get("text", raw), markup=False, highlight=False)
                except (ValueError, TypeError):
                    console.print(str(raw), markup=False, highlight=False)
                if not follow:
                    break

    try:
        asyncio.run(stream())
    except KeyboardInterrupt:
        pass


# -- apps -----------------------------------------------------------------
@app_app.command("list")
def app_list(ctx: typer.Context, selector: str,
             user_only: bool = typer.Option(False, "--user", help="Only third-party apps.")):
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        res = c.get(f"/sandboxes/{inst['uuid']}/apps") or {}
    apps = res.get("apps", res if isinstance(res, list) else [])
    if user_only:
        apps = [a for a in apps if a.get("third_party")]
    if cfg(ctx).json:
        return emit(cfg(ctx), apps)
    table(f"Apps ({len(apps)})", ["package", "third-party"],
          [[a.get("package"), a.get("third_party", "")] for a in apps])


@app_app.command("install")
def app_install(ctx: typer.Context, selector: str,
                apk: list[Path] = typer.Argument(..., help="One .apk, or several split APKs.")):
    for p in apk:
        if not p.exists():
            raise fail(f"no such file: {p}")
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        res = c.post_files(f"/sandboxes/{inst['uuid']}/apps/install",
                           files=[("file", p) for p in apk])
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"installed {', '.join(p.name for p in apk)}")


@app_app.command("uninstall")
def app_uninstall(ctx: typer.Context, selector: str, package: str):
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        c.post(f"/sandboxes/{inst['uuid']}/apps/uninstall", json={"package": package})
    ok(f"uninstalled {package}")


# -- files ----------------------------------------------------------------
@file_app.command("ls")
def file_ls(ctx: typer.Context, selector: str,
            path: str = typer.Argument("/sdcard", help="Directory on the device.")):
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        res = c.get(f"/sandboxes/{inst['uuid']}/files", params={"path": path}) or {}
    entries = res.get("entries", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    table(res.get("path", path), ["name", "size", "dir", "mode"],
          [[e.get("name"), e.get("size"), "d" if e.get("is_dir") else "", e.get("mode")]
           for e in entries])


@file_app.command("push")
def file_push(ctx: typer.Context, selector: str, local: Path,
              dest: str = typer.Argument(..., help="Destination directory on the device.")):
    """Upload a local file into a device directory."""
    if not local.exists():
        raise fail(f"no such file: {local}")
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        res = c.post_files(f"/sandboxes/{inst['uuid']}/files/upload",
                           files=[("file", local)], data={"path": dest})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"pushed {local.name} → {dest}")


@file_app.command("pull")
def file_pull(ctx: typer.Context, selector: str, remote: str,
              out: Path = typer.Option(None, "--out", "-o", help="Local destination.")):
    """Download a device file (via a short-lived signed grant)."""
    with client(ctx) as c:
        inst = _resolve(ctx, selector)
        grant = c.post(f"/sandboxes/{inst['uuid']}/files/grant", json={"path": remote})
        dest = out or Path(grant.get("filename") or remote.rsplit("/", 1)[-1] or "download")
        n = c.download(cfg(ctx).url.rstrip("/") + grant["url"], dest)
    ok(f"pulled {remote} → {dest} ({n} bytes)")
