"""Connection config, resolved from flags then environment.

Primary env: ORCHARD_API_URL, ORCHARD_API_KEY. ORCHARD_URL is accepted as a
legacy alias for the URL. ORCHARD_ORG / ORCHARD_WS pick the org / workspace.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

# Default control-plane endpoint when neither --url nor $ORCHARD_API_URL is set.
# Self-hosters and local dev override it via the flag or env var.
DEFAULT_API_URL = "https://app.tryorchard.dev"


@dataclass
class Config:
    url: str
    token: str
    org: str | None = None
    ws: str | None = None
    json: bool = False

    @property
    def api_base(self) -> str:
        """REST base, e.g. https://host/api."""
        return self.url.rstrip("/") + "/api"

    @property
    def ws_base(self) -> str:
        """WebSocket origin, e.g. wss://host (path/query of --url dropped)."""
        parts = urlsplit(self.url)
        scheme = "wss" if parts.scheme == "https" else "ws"
        return f"{scheme}://{parts.netloc}"


def from_env(url: str | None, token: str | None, org: str | None,
             ws: str | None, json_out: bool) -> Config | None:
    """Flag value wins over env; returns None if url or token is missing so the
    caller can print a friendly error (Typer envvar= already folds env in, this
    is the fallback/validation path for direct construction)."""
    url = url or os.environ.get("ORCHARD_API_URL") or os.environ.get("ORCHARD_URL") or DEFAULT_API_URL
    token = token or os.environ.get("ORCHARD_API_KEY")
    org = org or os.environ.get("ORCHARD_ORG")
    ws = ws or os.environ.get("ORCHARD_WS")
    if not url or not token:
        return None
    return Config(url=url, token=token, org=org, ws=ws, json=json_out)
