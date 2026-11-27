"""`orchard key …`, `orchard team …`, `orchard member …`."""
from __future__ import annotations

import typer

from .context import cfg, client
from .output import console, emit, fail, ok, table
from .selector import SelectorError, resolve

key_app = typer.Typer(no_args_is_help=True, help="API keys, including fine-grained scoped keys.")
team_app = typer.Typer(no_args_is_help=True, help="Workspaces (teams) in your org.")
member_app = typer.Typer(no_args_is_help=True, help="Org members and invites.")


# -- keys -----------------------------------------------------------------
def _scope_summary(t: dict) -> str:
    bits = []
    if t.get("sandbox_uuids"):
        bits.append(f"{len(t['sandbox_uuids'])} sandbox(es)")
    if t.get("tag"):
        bits.append(f"tag:{t['tag']}")
    if t.get("allowed_features") is not None:
        bits.append("caps:" + ",".join(t["allowed_features"]) if t["allowed_features"] else "caps:none")
    return "; ".join(bits) or "all (org-wide)"


@key_app.command("list")
def key_list(ctx: typer.Context):
    with client(ctx) as c:
        rows = c.get("/tokens") or []
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table("API keys", ["id", "name", "hint", "scope", "expires", "last used"],
          [[t.get("id"), t.get("name"), f"{t.get('hint')}…", _scope_summary(t),
            t.get("expires_at") or "never", t.get("last_used") or "-"] for t in rows])


@key_app.command("add")
def key_add(ctx: typer.Context, name: str,
            sandbox: list[str] = typer.Option(None, "--sandbox",
                help="Limit the key to this sandbox (uuid/name/tag). Repeatable."),
            tag: str = typer.Option(None, "--tag",
                help="Limit the key to all sandboxes carrying this tag (incl. future)."),
            cap: list[str] = typer.Option(None, "--cap",
                help="Allow only these capabilities (feature keys). Repeatable."),
            expires: int = typer.Option(None, "--expires", help="Days until the key expires.")):
    """Mint an API key. Prints the secret once — store it now."""
    body: dict = {"name": name}
    if expires is not None:
        body["expires_in_days"] = expires
    if tag:
        body["tag"] = tag
    if cap:
        body["capabilities"] = cap
    if sandbox:
        with client(ctx) as c:
            uuids = []
            for sel in sandbox:
                try:
                    uuids.append(resolve(c, sel)["uuid"])
                except SelectorError as e:
                    raise fail(str(e))
        body["sandbox_uuids"] = uuids
    with client(ctx) as c:
        res = c.post("/tokens", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"created key {name} — scope: {_scope_summary(res)}")
    console.print(f"\n  [bold]{res['token']}[/bold]\n")
    console.print("[yellow]This is shown once. Export it as ORCHARD_API_KEY.[/yellow]")


@key_app.command("revoke")
def key_revoke(ctx: typer.Context, key_id: int):
    with client(ctx) as c:
        c.delete(f"/tokens/{key_id}")
    ok(f"revoked key {key_id}")


# -- teams (workspaces) ---------------------------------------------------
@team_app.command("list")
def team_list(ctx: typer.Context):
    with client(ctx) as c:
        me = c.get("/me") or {}
    rows = me.get("workspaces", [])
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table("Workspaces", ["slug", "name", "role"],
          [[w.get("slug"), w.get("name"), w.get("role")] for w in rows])


@team_app.command("create")
def team_create(ctx: typer.Context, name: str):
    with client(ctx) as c:
        res = c.post("/workspaces", json={"name": name})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"created workspace {res.get('slug', name)}")


@team_app.command("rm")
def team_rm(ctx: typer.Context, slug: str,
            yes: bool = typer.Option(False, "--yes", "-y")):
    if not yes:
        typer.confirm(f"Delete workspace {slug}?", abort=True)
    with client(ctx) as c:
        c.delete(f"/workspaces/{slug}")
    ok(f"deleted workspace {slug}")


# -- members --------------------------------------------------------------
@member_app.command("list")
def member_list(ctx: typer.Context):
    with client(ctx) as c:
        rows = c.get("/org/members") or []
    if cfg(ctx).json:
        return emit(cfg(ctx), rows)
    table("Members", ["id", "username", "role", "active"],
          [[m.get("id"), m.get("username"), m.get("role"), m.get("is_active", True)] for m in rows])


@member_app.command("invite")
def member_invite(ctx: typer.Context,
                  role: str = typer.Option("member", "--role", help="member | admin")):
    """Create an org invite token."""
    with client(ctx) as c:
        res = c.post("/org/invites", json={"role": role})
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok("invite created")
    console.print(f"\n  token: [bold]{res.get('token')}[/bold]  (expires {res.get('expires_at')})\n")


@member_app.command("role")
def member_role(ctx: typer.Context, member_id: int, role: str):
    with client(ctx) as c:
        c.patch(f"/org/members/{member_id}", json={"role": role})
    ok(f"member {member_id} is now {role}")


@member_app.command("rm")
def member_rm(ctx: typer.Context, member_id: int,
              yes: bool = typer.Option(False, "--yes", "-y")):
    if not yes:
        typer.confirm(f"Remove member {member_id} from the org?", abort=True)
    with client(ctx) as c:
        c.delete(f"/org/members/{member_id}")
    ok(f"removed member {member_id}")
