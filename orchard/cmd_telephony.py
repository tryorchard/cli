"""`orchard telephony …` — inject an inbound SMS or drive a GSM voice call.

SMS works on Android (AVD + Cuttlefish) now, and on iOS once the vphoned
telephony hook is present on the guest. Voice-call actions are Android-only
(the emulator's modem simulator); there is no iOS voice-call simulation.
"""
from __future__ import annotations

import typer

from .context import cfg, client
from .output import emit, fail, ok
from .selector import SelectorError, resolve

app = typer.Typer(no_args_is_help=True, help="Inject inbound SMS / GSM calls into a device.")

_CALL_ACTIONS = ("call", "accept", "busy", "cancel", "hold")


def _telephony(ctx: typer.Context, selector: str, body: dict, said: str) -> None:
    with client(ctx) as c:
        try:
            inst = resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))
        res = c.post(f"/sandboxes/{inst['uuid']}/telephony", json=body)
    if cfg(ctx).json:
        return emit(cfg(ctx), res)
    ok(f"{said} → {inst.get('name')}")


@app.command()
def sms(ctx: typer.Context, selector: str, number: str = "", text: str = "",
        pdu: str = typer.Option("", "--pdu", help="raw SMS PDU as even-length hex (binary/flash/MMS)")) -> None:
    """Deliver an inbound SMS: NUMBER TEXT, or a raw --pdu <hex>."""
    if pdu:
        _telephony(ctx, selector, {"sms": {"pdu": pdu}}, "raw-PDU sms")
    elif number and text:
        _telephony(ctx, selector, {"sms": {"number": number, "text": text}}, f"sms from {number}")
    else:
        raise fail("provide NUMBER and TEXT, or --pdu <hex>")


@app.command()
def call(ctx: typer.Context, selector: str, action: str, number: str = "") -> None:
    """Drive a GSM voice call (Android): call|accept|busy|cancel|hold [NUMBER]."""
    if action not in _CALL_ACTIONS:
        raise fail(f"action must be one of {', '.join(_CALL_ACTIONS)}")
    _telephony(ctx, selector, {"call": {"action": action, "number": number or None}},
               f"gsm {action}")
