"""Orchard CLI root: global connection options + the command tree.

    orchard sandbox list
    orchard tag set <sel> payments --color "#22c55e"
    orchard adb <sel>            # bridge adb to a local port
    orchard scrcpy <sel>         # Android live screen (adb + scrcpy)
    orchard vnc <sel>            # iOS VM live screen (RFB + viewer)
    orchard shell <sel>          # interactive device shell
    orchard key add k --sandbox <sel> --cap shell --cap logs --expires 7
"""
from __future__ import annotations

import typer

from . import (cmd_access, cmd_debugger, cmd_exec, cmd_frida, cmd_input,
               cmd_kernel, cmd_lifecycle, cmd_net, cmd_record, cmd_relay,
               cmd_remote, cmd_sandbox, cmd_telephony)
from .client import ApiError
from .config import Config, DEFAULT_API_URL
from .output import err_console
from .selector import SelectorError

app = typer.Typer(no_args_is_help=True, add_completion=True,
                  help="Orchard CLI — manage sandboxes and reach them live.")

app.add_typer(cmd_sandbox.app, name="sandbox")
app.add_typer(cmd_sandbox.tag_app, name="tag")
app.add_typer(cmd_kernel.app, name="kernel")
app.add_typer(cmd_input.app, name="input")
app.add_typer(cmd_telephony.app, name="telephony")
app.add_typer(cmd_relay.app, name="relay")
app.add_typer(cmd_frida.app, name="frida")
app.add_typer(cmd_record.app, name="record")
app.add_typer(cmd_debugger.app, name="debugger")
app.add_typer(cmd_lifecycle.snapshot_app, name="snapshot")
app.add_typer(cmd_lifecycle.template_app, name="template")
app.add_typer(cmd_access.key_app, name="key")
app.add_typer(cmd_access.team_app, name="team")
app.add_typer(cmd_access.member_app, name="member")
cmd_net.register(app)      # adb, tunnel, scrcpy, vnc, screen
cmd_exec.register(app)     # shell, logs, app *, file *
cmd_remote.register(app)   # remote (cloud) sandboxes: create/ls/shell/push/pull/logs/metrics


@app.callback()
def main(
    ctx: typer.Context,
    url: str = typer.Option(DEFAULT_API_URL, "--url", envvar=["ORCHARD_API_URL", "ORCHARD_URL"],
                            help="Control-plane URL (defaults to Orchard Cloud; or $ORCHARD_API_URL)."),
    token: str = typer.Option(None, "--token", envvar="ORCHARD_API_KEY",
                              help="Orchard API key (or $ORCHARD_API_KEY)."),
    org: str = typer.Option(None, "--org", envvar="ORCHARD_ORG", help="Org slug."),
    ws: str = typer.Option(None, "--ws", envvar="ORCHARD_WS", help="Workspace slug."),
    json_output: bool = typer.Option(False, "--json", help="Machine-readable JSON output."),
):
    """Resolve connection config once and hang it on the context."""
    if not token:
        err_console.print(
            "[red]error:[/red] set --token or $ORCHARD_API_KEY (get one at https://platform.tryorchard.dev)")
        raise typer.Exit(2)
    ctx.obj = Config(url=url, token=token, org=org, ws=ws, json=json_output)


def _run() -> None:
    """Entry wrapper: turn API/selector errors into clean one-line messages
    instead of tracebacks, while letting Click handle usage/help/abort itself.
    Typer vendors click; fall back to a real click install on older versions."""
    try:
        from typer._click import exceptions as cexc
    except Exception:   # pragma: no cover - older typer uses the real click
        from click import exceptions as cexc
    # typer's vendored click shim doesn't always re-export Exit; only reference
    # the ones that exist so a normal exit never trips an AttributeError.
    exit_types = tuple(t for t in (typer.Exit, getattr(cexc, "Exit", None)) if t)

    try:
        app(standalone_mode=False)
    except (ApiError, SelectorError) as e:
        err_console.print(f"[red]error:[/red] {e}")
        raise SystemExit(1)
    except typer.Abort:
        err_console.print("aborted")
        raise SystemExit(1)
    except cexc.ClickException as e:            # usage errors, bad options
        e.show()
        raise SystemExit(e.exit_code)
    except exit_types as e:                     # normal exits incl. --help/--version
        raise SystemExit(getattr(e, "exit_code", 0))
    except KeyboardInterrupt:
        raise SystemExit(130)


if __name__ == "__main__":
    _run()
