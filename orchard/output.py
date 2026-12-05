"""Terminal output: Rich tables for humans, JSON when --json is set."""
from __future__ import annotations

import contextlib
import json
import sys
from collections.abc import Callable, Iterator

import typer
from rich.console import Console
from rich.progress import (BarColumn, DownloadColumn, Progress, TextColumn,
                           TimeRemainingColumn, TransferSpeedColumn)
from rich.table import Table

console = Console()
err_console = Console(stderr=True)


def emit(cfg, obj) -> None:
    """Dump a value as JSON (used by every command under --json)."""
    if cfg.json:
        json.dump(obj, sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")


def fail(message: str, code: int = 1) -> "typer.Exit":
    err_console.print(f"[red]error:[/red] {message}")
    raise typer.Exit(code)


def ok(message: str) -> None:
    console.print(f"[green]✓[/green] {message}")


def console_status(message: str):
    """A live spinner for a slow step (connecting, copying, uploading), so the user
    sees the connection is being made. A no-op-ish context when output isn't a TTY
    (piped/CI) — Rich prints a static line instead of animating."""
    return console.status(f"[cyan]{message}[/cyan]", spinner="dots")


@contextlib.contextmanager
def transfer_progress(description: str, total: int | None) -> Iterator[Callable[[int], None]]:
    """Yield an `advance(n_bytes)` callback backed by a live transfer bar (percent,
    size, speed, ETA) drawn on stderr, so a --json body on stdout stays clean. Pass
    `total=None` for a download of unknown size (indeterminate bar). The bar is
    transient (erased when done) and a no-op when stderr isn't a TTY (piped / CI)."""
    if not err_console.is_terminal:
        yield lambda _n: None
        return
    with Progress(TextColumn("[cyan]{task.description}"), BarColumn(),
                  DownloadColumn(), TransferSpeedColumn(), TimeRemainingColumn(),
                  console=err_console, transient=True) as prog:
        task = prog.add_task(description, total=total)
        yield lambda n: prog.advance(task, n)


def table(title: str, columns: list[str], rows: list[list[str]]) -> None:
    t = Table(title=title, title_justify="left", header_style="bold")
    for c in columns:
        t.add_column(c)
    for r in rows:
        t.add_row(*[("" if v is None else str(v)) for v in r])
    console.print(t)


def tag_cell(inst: dict) -> str:
    """A sandbox's tag, colored with its chosen hex if present."""
    tag = inst.get("tag") or "-"
    color = inst.get("tag_color")
    return f"[{color}]{tag}[/{color}]" if color and tag != "-" else tag
