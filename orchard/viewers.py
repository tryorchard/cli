"""Launch a local viewer against a bridged port. Never hard-fails: if the
viewer binary is absent we print the address so the user can connect by hand."""
from __future__ import annotations

import shutil
import subprocess
import sys

from .output import console, ok


def _which(*names: str) -> str | None:
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def adb_connect(serial: str) -> bool:
    """`adb connect <serial>` so a local tool can see the bridged device."""
    adb = _which("adb")
    if not adb:
        console.print(f"[yellow]adb not found[/yellow] — run: adb connect {serial}")
        return False
    subprocess.run([adb, "connect", serial], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def run_scrcpy(serial: str) -> bool:
    """Block on scrcpy against the bridged device; return False (so the caller
    keeps the bridge open) if scrcpy isn't installed."""
    scrcpy = _which("scrcpy")
    if not scrcpy:
        console.print(f"[yellow]scrcpy not found.[/yellow] The device is bridged at "
                      f"[bold]{serial}[/bold] — run: scrcpy -s {serial}")
        return False
    ok(f"launching scrcpy against {serial} (close the window to stop)")
    subprocess.run([scrcpy, "-s", serial], check=False)
    return True


def launch_vnc(host: str, port: int, password: str) -> bool:
    """Open a VNC viewer at host:port; return False (so the caller keeps the
    bridge open) if no viewer is installed."""
    addr = f"{host}:{port}"
    viewer = _which("vncviewer", "tigervnc", "gvncviewer", "xtightvncviewer")
    if viewer:
        ok(f"launching {viewer.split('/')[-1]} at {addr} (password: {password})")
        subprocess.run([viewer, addr], check=False)
        return True
    if sys.platform == "darwin":          # macOS Screen Sharing understands vnc://
        ok(f"opening vnc://{addr} (password: {password})")
        subprocess.run(["open", f"vnc://{addr}"], check=False)
        return True
    console.print(f"[yellow]No VNC viewer found.[/yellow] Connect your client to "
                  f"[bold]vnc://{addr}[/bold] (password: [bold]{password}[/bold]).")
    return False


def open_webrtc_player(url: str) -> bool:
    """Open a browser WebRTC player pointed at `url`. Finds the standalone player
    (env ORCHARD_WEBRTC_PLAYER, else the installed orchard_agent package), writes
    a temp copy with the signaling URL prefilled, and opens it in the browser.
    Returns False (so the caller prints guidance) if no player file is available."""
    import os
    import re
    import tempfile
    import webbrowser
    from pathlib import Path

    src = os.environ.get("ORCHARD_WEBRTC_PLAYER")
    player = Path(src) if src else None
    if player is None:
        try:
            import importlib.util
            spec = importlib.util.find_spec("orchard_agent")
            if spec and spec.origin:
                player = Path(spec.origin).parent / "webrtc_player.html"
        except Exception:
            player = None
    if not player or not player.is_file():
        return False
    html = player.read_text(encoding="utf-8", errors="replace")
    # Prefill the player's WS URL input (… id="url" … value="…").
    html = re.sub(r'(id="url"[^>]*\svalue=")[^"]*(")',
                  lambda m: m.group(1) + url + m.group(2), html, count=1)
    tmp = Path(tempfile.gettempdir()) / "orchard-webrtc-player.html"
    tmp.write_text(html, encoding="utf-8")
    ok(f"opening WebRTC player in your browser ({tmp})")
    return webbrowser.open(tmp.as_uri())
