"""Bridge between the Typer context and the transport objects."""
from __future__ import annotations

import typer

from .client import Client
from .config import Config


def cfg(ctx: typer.Context) -> Config:
    return ctx.obj


def client(ctx: typer.Context) -> Client:
    """A fresh REST client for this invocation (cheap; close via `with`)."""
    return Client(ctx.obj)
