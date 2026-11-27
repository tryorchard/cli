#!/usr/bin/env python3
"""Generate docs/reference.md from the live CLI: every command, argument and option
with its help, env var and default. Run from the repo root: python docs/gen_reference.py"""
from __future__ import annotations

import click
import typer

from orchard.cli import app

ROOT = typer.main.get_command(app)


def _type_name(p: click.Parameter) -> str:
    t = getattr(p, "type", None)
    name = getattr(t, "name", "") or ""
    if name in ("text", "", "string"):
        return "TEXT"
    return name.upper()


def _opt(p: click.Option) -> str:
    flags = ", ".join(f"`{o}`" for o in p.opts + p.secondary_opts)
    bits = [flags]
    if not p.is_flag:
        bits.append(f"`<{_type_name(p)}>`")
    line = "- " + " ".join(bits)
    meta = []
    if p.required:
        meta.append("required")
    env = p.envvar if isinstance(p.envvar, str) else (", ".join(p.envvar) if p.envvar else "")
    if env:
        meta.append(f"env `{env}`")
    if p.default not in (None, False) and not p.required:
        meta.append(f"default `{p.default}`")
    if meta:
        line += "  — " + "; ".join(meta)
    if p.help:
        line += f"\n  {p.help}"
    return line


def _arg(p: click.Argument) -> str:
    line = f"- `{p.name}`"
    if p.required:
        line += "  — required"
    help_txt = getattr(p, "help", None)
    if help_txt:
        line += f"\n  {help_txt}"
    return line


def render(name: str, cmd: click.Command, depth: int, out: list[str]) -> None:
    heading = "#" * min(depth + 1, 6)
    out.append(f"{heading} `{name}`\n")
    if cmd.help:
        out.append(cmd.help.strip() + "\n")
    if getattr(cmd, "commands", None):          # a group (Typer/Click groups aren't click.Group subclasses)
        subs = sorted(cmd.commands.items())
        out.append("Subcommands: " + ", ".join(f"`{n}`" for n, _ in subs) + "\n")
        for sub_name, sub in subs:
            render(f"{name} {sub_name}", sub, depth + 1, out)
        return
    args = [p for p in cmd.params if p.param_type_name == "argument"]
    opts = [p for p in cmd.params if p.param_type_name == "option" and p.name != "help"]
    if args:
        out.append("**Arguments**\n")
        out.extend(_arg(a) for a in args)
        out.append("")
    if opts:
        out.append("**Options**\n")
        out.extend(_opt(o) for o in opts)
        out.append("")


def main() -> None:
    out: list[str] = [
        "# Command reference\n",
        "_Generated from the CLI itself (`python docs/gen_reference.py`); every command, "
        "argument and option below is exactly what the tool accepts._\n",
        "## Global options\n",
        "Passed to any command, or set once as environment variables:\n",
        "| Flag | Env var | Meaning |",
        "|---|---|---|",
        "| `--url` | `ORCHARD_API_URL` (`ORCHARD_URL` legacy) | Control-plane URL (defaults to `https://app.tryorchard.dev`) |",
        "| `--token` | `ORCHARD_API_KEY` | API key (or a JWT) |",
        "| `--org` | `ORCHARD_ORG` | Organization slug |",
        "| `--ws` | `ORCHARD_WS` | Workspace slug |",
        "| `--json` | — | Machine-readable JSON output |",
        "",
        "## Commands\n",
    ]
    for name, cmd in sorted(ROOT.commands.items()):
        render(name, cmd, 2, out)
    text = "\n".join(out).rstrip() + "\n"
    import pathlib
    dest = pathlib.Path(__file__).parent / "reference.md"
    dest.write_text(text)
    print(f"wrote {dest} ({text.count(chr(10))} lines)")


if __name__ == "__main__":
    main()
