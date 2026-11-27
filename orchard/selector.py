"""Resolve a human-friendly sandbox selector to a concrete instance.

Precedence: exact uuid, uuid prefix, exact name/display_name, then tag. The full
instance dict is returned so callers get provider/platform/runtime/vnc without a
second round-trip. Node sandboxes only (they carry a uuid); remote cloud rows are
addressed differently and are out of scope for v1 transports.
"""
from __future__ import annotations

from .client import Client


class SelectorError(Exception):
    pass


def _instances(client: Client) -> list[dict]:
    data = client.get("/instances") or {}
    return [i for i in data.get("instances", []) if i.get("uuid")]


def _fmt(matches: list[dict]) -> str:
    return "\n".join(
        f"  {i.get('name', '?'):<24} {i['uuid']}  tag={i.get('tag') or '-'}  node={i.get('node') or '-'}"
        for i in matches)


def resolve(client: Client, selector: str) -> dict:
    """Exactly one sandbox, or SelectorError (0 or >1 matches)."""
    matches = resolve_all(client, selector)
    if not matches:
        raise SelectorError(f"no sandbox matches {selector!r}")
    if len(matches) > 1:
        raise SelectorError(
            f"{selector!r} matches {len(matches)} sandboxes — be more specific:\n"
            + _fmt(matches))
    return matches[0]


def resolve_all(client: Client, selector: str) -> list[dict]:
    """Every sandbox the selector matches, by the first precedence tier that
    hits. Tag selectors legitimately return many; single-target callers use
    resolve() which rejects >1."""
    instances = _instances(client)
    tiers = (
        lambda i: i["uuid"] == selector,
        lambda i: i["uuid"].startswith(selector),
        lambda i: selector in (i.get("name"), i.get("display_name")),
        lambda i: bool(selector) and i.get("tag") == selector,
    )
    for pred in tiers:
        hit = [i for i in instances if pred(i)]
        if hit:
            return hit
    return []
