"""`orchard snapshot …` and `orchard template …`."""
from __future__ import annotations

import typer

from .context import cfg, client
from .output import console_status, emit, fail, ok, table
from .selector import SelectorError, resolve

snapshot_app = typer.Typer(no_args_is_help=True, help="Point-in-time sandbox snapshots.")
template_app = typer.Typer(no_args_is_help=True, help="Reusable sandbox templates.")


def _resolve(c, selector: str) -> dict:
    try:
        return resolve(c, selector)
    except SelectorError as e:
        raise fail(str(e))


# -- snapshots ------------------------------------------------------------
@snapshot_app.command("list")
def snap_list(ctx: typer.Context,
              selector: str = typer.Argument(None, help="Limit to one sandbox (else whole org).")):
    with client(ctx) as c:
        if selector:
            inst = _resolve(c, selector)
            rows = c.get(f"/sandboxes/{inst['uuid']}/snapshots") or []
        else:
            rows = c.get("/snapshots") or []
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table("Snapshots", ["name", "sandbox", "when", "by"],
          [[s.get("name"), s.get("instance_key"), s.get("created_at"), s.get("created_by")]
           for s in rows])


@snapshot_app.command("create")
def snap_create(ctx: typer.Context, selector: str, name: str):
    with client(ctx) as c:
        inst = _resolve(c, selector)
        c.post(f"/sandboxes/{inst['uuid']}/snapshots", json={"name": name})
    ok(f"snapshot {name} of {inst.get('name')}")


@snapshot_app.command("restore")
def snap_restore(ctx: typer.Context, selector: str, name: str):
    with client(ctx) as c:
        inst = _resolve(c, selector)
        c.post(f"/sandboxes/{inst['uuid']}/snapshots/{name}")
    ok(f"restored {inst.get('name')} to {name}")


@snapshot_app.command("rm")
def snap_rm(ctx: typer.Context, selector: str, name: str):
    with client(ctx) as c:
        inst = _resolve(c, selector)
        c.delete(f"/sandboxes/{inst['uuid']}/snapshots/{name}")
    ok(f"removed snapshot {name}")


# -- templates ------------------------------------------------------------
@template_app.command("list")
def tmpl_list(ctx: typer.Context):
    with client(ctx) as c:
        rows = c.get("/templates") or []
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table("Templates", ["id", "name", "visibility", "by"],
          [[t.get("id"), t.get("name"), t.get("visibility"), t.get("created_by")] for t in rows])


@template_app.command("save")
def tmpl_save(ctx: typer.Context, selector: str, name: str,
              visibility: str = typer.Option("private", "--visibility", help="private | org"),
              description: str = typer.Option("", "--description"),
              snapshot: str = typer.Option(None, "--snapshot",
                  help="Capture a named snapshot in the template, so a sandbox launched from it "
                       "resumes that snapshot (the device must be stopped first).")):
    """Save a sandbox as a template — optionally embedding a snapshot to boot from.

    To launch a new sandbox from a snapshot: ``snapshot create`` it, ``sandbox stop``
    the device, ``template save <device> <name> --snapshot <snap>``, then
    ``template launch <id> <new-name>``.
    """
    with client(ctx) as c:
        inst = _resolve(c, selector)
        body = {"name": name, "visibility": visibility, "description": description}
        if snapshot:
            body["snapshot"] = snapshot
        res = c.post(f"/sandboxes/{inst['uuid']}/template", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"saved template {name}" + (f" from snapshot {snapshot}" if snapshot else ""))


@template_app.command("launch")
def tmpl_launch(ctx: typer.Context, template_id: str, name: str):
    with client(ctx) as c:
        res = c.post(f"/templates/{template_id}/launch", json={"name": name})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"launched {name} from template {template_id}")


@template_app.command("rm")
def tmpl_rm(ctx: typer.Context, template_id: str):
    with client(ctx) as c:
        c.delete(f"/templates/{template_id}")
    ok(f"removed template {template_id}")


@template_app.command("export")
def tmpl_export(ctx: typer.Context, selector: str,
                output: str = typer.Option(None, "--output", "-o",
                                           help="Where to write the .tar (default: ./<name>.tar).")):
    """Export a stopped sandbox's AVD as a portable profile (.tar) others can import."""
    from pathlib import Path
    with client(ctx) as c:
        inst = _resolve(c, selector)
        with console_status(f"Building the profile on the node (this copies the disk, ~GB)…"):
            meta = c.post(f"/sandboxes/{inst['uuid']}/avd/export")
        filename = meta["filename"]
        dest = Path(output) if output else Path(filename)
        size_mb = (meta.get("size_bytes") or 0) / 1e6
        with console_status(f"Downloading {filename} ({size_mb:.0f} MB)…"):
            got = c.stream_to_file(f"/sandboxes/{inst['uuid']}/avd/export/{filename}", dest)
    if cfg(ctx).json:
        return emit(cfg(ctx), {**meta, "saved_to": str(dest), "bytes": got})
    ok(f"exported {inst.get('name')} → {dest} ({got / 1e6:.0f} MB, image {meta.get('system_image')})")


@template_app.command("import")
def tmpl_import(ctx: typer.Context,
                file: str = typer.Argument(..., help="The .tar profile to import."),
                name: str = typer.Argument(..., help="A name for the template."),
                node: str = typer.Option(..., "--node", help="Node to import the template onto."),
                provider: str = typer.Option("android", "--provider"),
                install_image: bool = typer.Option(
                    False, "--install-image", help="Download the base system image if missing.")):
    """Import an AVD profile (.tar) onto a node as a reusable template.

    The .tar is streamed DIRECTLY from here to the node (the control plane only
    authorizes and records it), so a multi-GB profile never passes through the backend.
    """
    from pathlib import Path
    p = Path(file)
    if not p.is_file():
        raise fail(f"no such file: {file}")
    mb = p.stat().st_size / 1e6
    with client(ctx) as c:
        with console_status(f"Preparing the import on {node}…"):
            grant = c.post(f"/nodes/{node}/templates/import/begin",
                           json={"name": name, "provider": provider,
                                 "install_image": install_image})
        with console_status(f"Uploading {p.name} ({mb:.0f} MB) straight to {node} and installing…"):
            agent_res = c.stream_file_to(grant["agent_url"], grant["upload_path"],
                                         grant["agent_token"], p)
        with console_status("Recording the template…"):
            res = c.post(f"/nodes/{node}/templates/import/commit",
                         json={"template_id": grant["template_id"], "provider": provider, "name": name})
    if cfg(ctx).json:
        return emit(cfg(ctx), {**res, "agent": agent_res})
    hint = "" if agent_res.get("system_image_installed", True) else \
        " (base image missing — run with --install-image or install it on the node)"
    ok(f"imported template {res.get('name')} (id {res.get('id') or res.get('template_id')}){hint}")
