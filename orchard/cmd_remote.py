"""Remote (cloud) sandboxes: e2b / daytona / modal.

Unlike node sandboxes (addressed by uuid via `device.py`), remote rows are
addressed by their numeric record id or their name; `_resolve` turns either into
the record id the `/remote/<id>` endpoints use."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import typer

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

from . import ptyshell, wsbridge
from .context import cfg, client
from .output import console, emit, fail, ok, table, transfer_progress

remote_app = typer.Typer(no_args_is_help=True,
                         help="Remote (cloud) sandboxes: e2b / daytona / modal.")
cred_app = typer.Typer(no_args_is_help=True, help="Provider credentials (API keys).")
remote_app.add_typer(cred_app, name="cred")


def register(app: typer.Typer) -> None:
    app.add_typer(remote_app, name="remote")


def _rows(c) -> list[dict]:
    data = c.get("/instances") or {}
    return [i for i in data.get("instances", []) if i.get("location") == "remote"]


def _resolve(ctx: typer.Context, ref: str) -> str:
    """A remote sandbox's uuid (the address the /remote endpoints take), from its
    name, uuid, or legacy numeric record id."""
    if _UUID.match(ref):
        return ref
    with client(ctx) as c:
        hit = [r for r in _rows(c)
               if ref in (r.get("name"), r.get("uuid"), str(r.get("record_id")), r.get("id"))]
    if not hit:
        raise fail(f"no remote sandbox matches {ref!r}")
    if len(hit) > 1:
        raise fail(f"{ref!r} matches {len(hit)} remote sandboxes - use the name or uuid")
    return hit[0]["uuid"]


# -- lifecycle ------------------------------------------------------------
@remote_app.command("ls")
def ls(ctx: typer.Context):
    """List this workspace's remote sandboxes."""
    with client(ctx) as c:
        rows = _rows(c)
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table(f"Remote sandboxes ({len(rows)})",
          ["name", "uuid", "provider", "state", "image"],
          [[r.get("name"), (r.get("uuid") or "")[:8], r.get("provider"),
            r.get("runtime", {}).get("state", "?"), r.get("image") or "-"] for r in rows])


@remote_app.command("sync")
def sync(ctx: typer.Context):
    """Adopt sandboxes launched directly on the provider (Modal/Daytona/E2B) so
    they show up and are manageable here, across every stored credential."""
    with client(ctx) as c:
        res = c.post("/remote/sync") or {}
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"adopted {res.get('adopted', 0)} of {res.get('live', 0)} provider sandboxes")


@remote_app.command("create")
def create(ctx: typer.Context, provider: str, name: str,
           image: str = typer.Option("", "--image", help="Image (registry tag, provider-specific)."),
           cpu: int = typer.Option(0, "--cpu", help="vCPUs (quota-checked)."),
           memory: int = typer.Option(0, "--memory", help="Memory in MB (quota-checked)."),
           region: str = typer.Option("", "--region"),
           ttl: int = typer.Option(0, "--ttl", help="Auto-terminate after N minutes (0 = none).")):
    """Create a remote sandbox (a provider credential must be stored first)."""
    body: dict = {"provider": provider, "name": name}
    if image:
        body["image"] = image
    if cpu:
        body["cpu"] = cpu
    if memory:
        body["memory_mb"] = memory
    if region:
        body["region"] = region
    if ttl:
        body["ttl_minutes"] = ttl
    with client(ctx) as c:
        res = c.post("/remote/create", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"created {provider}/{name} ({res.get('uuid')})")


@remote_app.command("get")
def get(ctx: typer.Context, ref: str):
    """Show one remote sandbox."""
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        res = c.get(f"/remote/{pk}")
    emit(cfg(ctx), res) if cfg(ctx).json else console.print_json(data=res)


@remote_app.command("start")
def start(ctx: typer.Context, ref: str):
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        c.post(f"/remote/{pk}/start")
    ok(f"started {ref}")


@remote_app.command("stop")
def stop(ctx: typer.Context, ref: str):
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        c.post(f"/remote/{pk}/stop")
    ok(f"stopped {ref}")


@remote_app.command("rm")
def rm(ctx: typer.Context, ref: str):
    """Terminate a remote sandbox."""
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        c.delete(f"/remote/{pk}")
    ok(f"terminated {ref}")


# -- interaction ----------------------------------------------------------
@remote_app.command("shell")
def shell(ctx: typer.Context, ref: str):
    """Interactive shell in a remote sandbox."""
    pk = _resolve(ctx, ref)
    ptyshell.interactive_raw(cfg(ctx), wsbridge.raw_ws_url(cfg(ctx), f"ws/remote/{pk}/shell"))


@remote_app.command("logs")
def logs(ctx: typer.Context, ref: str):
    """Stream a remote sandbox's logs (Ctrl-C to stop)."""
    pk = _resolve(ctx, ref)
    c = cfg(ctx)

    async def stream() -> None:
        async with wsbridge.connect(wsbridge.raw_ws_url(c, f"ws/remote/{pk}/logs")) as ws:
            async for raw in ws:
                text = raw if isinstance(raw, str) else raw.decode(errors="replace")
                console.print(text, markup=False, highlight=False, end="")

    try:
        asyncio.run(stream())
    except KeyboardInterrupt:
        pass


@remote_app.command("metrics")
def metrics(ctx: typer.Context, ref: str):
    """A live resource sample (cpu/mem/uptime, sampled inside the sandbox)."""
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        res = c.get(f"/remote/{pk}/metrics") or {}
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    table("Metrics", ["field", "value"], [[k, res.get(k)] for k in
          ("state", "cpu_pct", "mem_used_mb", "mem_total_mb", "cores", "uptime_s")])


# -- files ----------------------------------------------------------------
@remote_app.command("push")
def push(ctx: typer.Context, ref: str, local: Path,
         dest: str = typer.Argument(None, help="Destination path in the sandbox.")):
    """Upload a local file into a remote sandbox."""
    if not local.exists():
        raise fail(f"no such file: {local}")
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        with transfer_progress(f"pushing {local.name}", local.stat().st_size) as adv:
            res = c.post_files(f"/remote/{pk}/files", files=[("file", local)],
                               data={"path": dest} if dest else None, progress=adv)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"pushed {local.name} -> {res.get('path')}")


@remote_app.command("pull")
def pull(ctx: typer.Context, ref: str, path: str,
         out: Path = typer.Option(None, "--out", "-o", help="Local destination.")):
    """Download a file out of a remote sandbox."""
    pk = _resolve(ctx, ref)
    with client(ctx) as c:
        data = c.get_content(f"/remote/{pk}/files/download", params={"path": path})
    dest = out or Path(path.rstrip("/").rsplit("/", 1)[-1] or "download")
    dest.write_bytes(data)
    ok(f"pulled {path} -> {dest} ({len(data)} bytes)")


# -- credentials ----------------------------------------------------------
@cred_app.command("ls")
def cred_ls(ctx: typer.Context):
    with client(ctx) as c:
        rows = c.get("/credentials") or []
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table(f"Credentials ({len(rows)})", ["id", "provider", "label", "in use"],
          [[r.get("id"), r.get("provider"), r.get("label") or "-", r.get("in_use")] for r in rows])


@cred_app.command("add")
def cred_add(ctx: typer.Context, provider: str, key: str,
             label: str = typer.Option("", "--label"),
             config: str = typer.Option("", "--config", help="Non-secret settings as JSON.")):
    """Store (and verify) a provider API key for this workspace."""
    body: dict = {"provider": provider, "key": key}
    if label:
        body["label"] = label
    if config:
        try:
            body["config"] = json.loads(config)
        except ValueError:
            raise fail("--config must be valid JSON")
    with client(ctx) as c:
        res = c.post("/credentials", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"stored {provider} credential (id {res.get('id')})")


@cred_app.command("rm")
def cred_rm(ctx: typer.Context, pk: int):
    with client(ctx) as c:
        c.delete(f"/credentials/{pk}")
    ok(f"removed credential {pk}")
