"""Live network channels: adb bridge, reverse tunnel, scrcpy, VNC, screen.

These are the folded-in successors of the standalone orchard_adb / orchard_tunnel
scripts (preserved as the orchard-adb / orchard-tunnel entry points below).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

import typer

from . import viewers, wsbridge
from .config import Config
from .context import cfg, client
from .output import console, fail, ok
from .selector import SelectorError, resolve

_ANDROID = {"android", "cuttlefish", "qemu"}


def register(app: typer.Typer) -> None:
    app.command("adb", help="Android: bridge the device's adb transport to a local TCP port.")(adb)
    app.command("idb", help="iOS: bridge the device's SSH/debug transport to a local TCP port.")(idb)
    app.command("forward", help="Port-forward a local port to a device port (or -r to expose a local port to the device).")(forward)
    app.command("gdb", help="Bridge a debug sandbox's guest-kernel gdb stub to a local port.")(gdb)
    app.command("tunnel", help="Reverse-tunnel a local proxy into the guest.")(tunnel)
    app.command("proxy", help="Show, set, or clear the device's HTTP(S) proxy.")(proxy)
    app.command("cert", help="Install/list/remove a custom CA in the device's system trust store.")(cert)
    app.command("mitm", help="One-shot HTTPS interception: install a CA + reverse-tunnel to your local proxy + point the device proxy at it.")(mitm)
    # One generic live-view command: it picks the right viewer for the device itself
    # (scrcpy for Android, VNC for an iOS VM, a browser/WebRTC player otherwise).
    app.command("ui", help="Open the device's live screen (auto-picked for the platform).")(ui)
    app.command("screen", hidden=True)(ui)   # deprecated alias for `ui`
    app.command("screenshot", help="Save a one-shot screenshot of any sandbox.")(screenshot)
    app.command("connect", help="Forward the device's debug transport (adb) to a local port.")(connect)


def _resolve(ctx: typer.Context, selector: str) -> dict:
    with client(ctx) as c:
        try:
            return resolve(c, selector)
        except SelectorError as e:
            raise fail(str(e))


async def _bridge_and_view(cfg_: Config, uuid: str, suffix: str, run_local, **extra) -> None:
    """Bridge <suffix> to an ephemeral local port, run a blocking local viewer
    against it, and tear the bridge down when the viewer exits."""
    loop = asyncio.get_running_loop()
    ready: asyncio.Future = loop.create_future()
    stop = asyncio.Event()

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(cfg_, uuid, suffix, **extra))

    server = asyncio.create_task(
        wsbridge.serve_local("127.0.0.1", 0, make_ws, ready, stop))
    try:
        port = await ready
        launched = await asyncio.to_thread(run_local, port)
        # No local viewer ran — keep the bridge open so the user can point their
        # own client at the printed address (Ctrl-C to stop).
        if launched is False:
            console.print("  bridge holding — Ctrl-C to stop")
            await stop.wait()
    finally:
        stop.set()
        server.cancel()


# -- adb ------------------------------------------------------------------
def adb(ctx: typer.Context, selector: str,
        listen: str = typer.Option("127.0.0.1:5555", "--listen", help="local host:port")):
    """Expose the device's adb transport locally; then `adb connect <listen>`."""
    inst = _resolve(ctx, selector)
    host, _, port = listen.rpartition(":")
    if not port.isdigit():
        raise fail("--listen must be host:port")
    c = cfg(ctx)

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(c, inst["uuid"], "adb"))

    def on_ready(bound):
        ok(f"adb bridge up on {host}:{bound} → {inst.get('name')}")
        console.print(f"  adb connect {host}:{bound}   (Ctrl-C to stop)")

    async def go():
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        ready.add_done_callback(lambda f: on_ready(f.result()))
        await wsbridge.serve_local(host, int(port), make_ws, ready)

    _amain(go())


# -- idb (iOS device transport) -------------------------------------------
def idb(ctx: typer.Context, selector: str,
        listen: str = typer.Option("127.0.0.1:22222", "--listen", help="local host:port")):
    """Expose an iOS device's SSH/debug transport locally, so ssh/scp/idb reach it."""
    inst = _resolve(ctx, selector)
    if _is_android(inst):
        raise fail(f"{inst.get('name')} is an Android device — use `orchard adb`.")
    host, _, port = listen.rpartition(":")
    if not port.isdigit():
        raise fail("--listen must be host:port")
    c = cfg(ctx)

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(c, inst["uuid"], "ssh"))

    def on_ready(bound):
        ok(f"iOS bridge up on {host}:{bound} → {inst.get('name')}")
        console.print(f"  ssh -p {bound} root@{host}   (Ctrl-C to stop)")

    async def go():
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        ready.add_done_callback(lambda f: on_ready(f.result()))
        await wsbridge.serve_local(host, int(port), make_ws, ready)

    _amain(go())


# -- forward / reverse port-forward ---------------------------------------
def forward(ctx: typer.Context, selector: str,
            spec: str = typer.Argument(..., help="forward <local>:<device>; with -r (reverse) <device>:<local>"),
            reverse: bool = typer.Option(False, "-r", "--reverse",
                                         help="reverse: expose your local port to the device (device:local)")):
    """Port-forward between your machine and the device, either direction.

    Default (forward): a connection to your localhost:<local> reaches the device's
    127.0.0.1:<device> - e.g. `orchard forward <dev> 7777:7777` to hit a service the
    app is listening on. With -r (reverse): the device's 127.0.0.1:<device> reaches a
    service on your localhost:<local> (Android only).
    """
    inst = _resolve(ctx, selector)
    a, _, b = spec.partition(":")
    if not a.isdigit() or not b.isdigit():
        raise fail("spec must be <port>:<port>")
    c = cfg(ctx)

    if reverse:
        device_port, local_port = int(a), int(b)
        if _is_android(inst) is False and inst.get("platform") == "ios":
            raise fail("reverse (-r) is Android-only; iOS has no adb reverse.")

        def log(level, text):
            {"ok": ok, "warn": lambda m: console.print(f"[yellow]{m}[/yellow]"),
             "error": lambda m: console.print(f"[red]{m}[/red]")}.get(level, console.print)(text)
        ok(f"reverse: device :{device_port} -> your 127.0.0.1:{local_port}  ({inst.get('name')})")
        rc = _amain(wsbridge.run_tunnel(c, inst["uuid"], "127.0.0.1", local_port, log,
                                        reverse_port=device_port))
        if rc:
            raise typer.Exit(rc)
        return

    local_port, device_port = int(a), int(b)

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(c, inst["uuid"], "forward", port=device_port))

    def on_ready(bound):
        ok(f"forward: your 127.0.0.1:{bound} -> device :{device_port}  ({inst.get('name')})")
        console.print(f"  connect to 127.0.0.1:{bound}   (Ctrl-C to stop)")

    async def go():
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        ready.add_done_callback(lambda f: on_ready(f.result()))
        await wsbridge.serve_local("127.0.0.1", local_port, make_ws, ready)

    _amain(go())


# -- gdb (guest kernel) ---------------------------------------------------
def gdb(ctx: typer.Context, selector: str,
        listen: str = typer.Option("127.0.0.1:1234", "--listen", help="local host:port")):
    """Expose a sandbox's guest-kernel gdb stub locally; then `gdb vmlinux` and
    `target remote <listen>`. Cuttlefish debug sandboxes, Android emulators and
    iOS VMs launched with kernel debugging."""
    inst = _resolve(ctx, selector)
    if inst.get("provider") not in (_ANDROID | {"vphone"}):
        raise fail(f"kernel gdb needs a device with a guest kernel; "
                   f"{inst.get('name')} is {inst.get('provider')}.")
    host, _, port = listen.rpartition(":")
    if not port.isdigit():
        raise fail("--listen must be host:port")
    c = cfg(ctx)

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(c, inst["uuid"], "gdb"))

    def on_ready(bound):
        ok(f"kernel gdb bridge up on {host}:{bound} → {inst.get('name')}")
        console.print(f"  gdb <vmlinux> -ex 'target remote {host}:{bound}'   (Ctrl-C to stop)")
        console.print("  no vmlinux locally? fetch the matching one: `orchard kernel download` "
                      "(`orchard kernel list <node>` shows it) — or omit it to debug without symbols")

    async def go():
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        ready.add_done_callback(lambda f: on_ready(f.result()))
        await wsbridge.serve_local(host, int(port), make_ws, ready)

    _amain(go())


# -- tunnel ---------------------------------------------------------------
def tunnel(ctx: typer.Context, selector: str,
           to: str = typer.Option(None, "--to", help="forward every guest connection to this one local proxy (e.g. 127.0.0.1:8080, a Burp). Omit for a full tunnel: the device reaches anything your machine can.")):
    """Open a reverse tunnel from the guest to your machine.

    With no --to this is a full tunnel (tailscale-style): the device's proxy traffic
    egresses through your machine, so it reaches your localhost, your LAN and the
    internet. Set the device proxy to the printed target (Traffic ▸ Proxy in the
    console). With --to, every connection is forwarded to that one proxy instead.
    """
    inst = _resolve(ctx, selector)
    to_host: str | None = None
    to_port = 0
    if to:
        to_host, _, to_port_s = to.rpartition(":")
        if not to_host or not to_port_s.isdigit():
            raise fail("--to must be host:port")
        to_port = int(to_port_s)
    c = cfg(ctx)

    def log(level, text):
        {"ok": ok, "warn": lambda m: console.print(f"[yellow]{m}[/yellow]"),
         "error": lambda m: console.print(f"[red]{m}[/red]")}.get(level, console.print)(text)

    rc = _amain(wsbridge.run_tunnel(c, inst["uuid"], to_host, to_port, log))
    if rc:
        raise typer.Exit(rc)


# -- proxy (direct) -------------------------------------------------------
def proxy(ctx: typer.Context, selector: str,
          set_to: str = typer.Option(None, "--set", help="point the device proxy at host:port (e.g. 10.0.2.2:8080)"),
          clear: bool = typer.Option(False, "--clear", help="remove the device proxy")):
    """Show, set, or clear the device's HTTP(S) proxy (direct host:port).

    With no flags, show the current proxy state and whether a reverse tunnel is
    up. For a proxy on your own machine behind NAT, use `orchard tunnel`.
    """
    inst = _resolve(ctx, selector)
    with client(ctx) as c:
        sb = c.sandbox(inst["uuid"])
        if clear:
            sb.clear_proxy()
            ok("proxy cleared")
            return
        if set_to:
            host, _, port = set_to.rpartition(":")
            if not host or not port.isdigit():
                raise fail("--set must be host:port")
            sb.set_proxy(host, int(port))
            ok(f"device proxy -> {host}:{port}")
            return
        st = sb.proxy_status()
        tun = (st.get("tunnel") or {}).get("enabled")
        console.print(f"proxy: {'on' if st.get('enabled') else 'off'} "
                      f"(mode={st.get('mode', '?')})  tunnel={'up' if tun else 'down'}")
        if st.get("host"):
            console.print(f"  target: {st['host']}:{st.get('port')}")


# -- cert (custom CA into the device trust store) -------------------------
def cert(ctx: typer.Context, selector: str,
         add: str = typer.Option(None, "--add", help="install this PEM CA file (your Burp/Caido/HTTPToolkit/mitmproxy root)"),
         remove: str = typer.Option(None, "--remove", help="remove a CA by its hash")):
    """Install, list, or remove a custom CA in the device's system trust store.

    Installing makes apps trust the CA (user certs aren't trusted on Android 7+), so
    your interception proxy can MITM HTTPS. Needs a rooted device. With no flags,
    show how many CAs are trusted.
    """
    inst = _resolve(ctx, selector)
    with client(ctx) as c:
        sb = c.sandbox(inst["uuid"])
        if add:
            r = sb.install_cert_file(add)
            ok(f"installed CA {r.get('hash')} — {r.get('detail', '')}")
            return
        if remove:
            sb.remove_cert(remove)
            ok(f"removed CA {remove}")
            return
        r = sb.list_certs()
        console.print(f"trusted CAs: {r.get('count')}")


# -- mitm (one-shot: cert + reverse tunnel + proxy) -----------------------
def mitm(ctx: typer.Context, selector: str,
         to: str = typer.Option(..., "--to", help="your local proxy as host:port (e.g. 127.0.0.1:8080, a Burp/mitmproxy)"),
         cert_file: str = typer.Option(None, "--cert", help="install this PEM CA file into the device trust store first (your proxy's root CA)")):
    """One-shot HTTPS interception against a proxy on YOUR machine.

    Installs your proxy's CA (with --cert; needs a rooted device), opens a reverse
    tunnel to --to, and points the device proxy at it automatically. Holds the tunnel
    open until Ctrl-C. Equivalent to `orchard cert --add` then `orchard tunnel --to`.
    """
    inst = _resolve(ctx, selector)
    to_host, _, to_port_s = to.rpartition(":")
    if not to_host or not to_port_s.isdigit():
        raise fail("--to must be host:port")
    to_port = int(to_port_s)
    if cert_file:
        with client(ctx) as c:
            r = c.sandbox(inst["uuid"]).install_cert_file(cert_file)
        ok(f"CA {r.get('hash')} installed — {r.get('detail', '')}")
    c = cfg(ctx)

    def log(level, text):
        {"ok": ok, "warn": lambda m: console.print(f"[yellow]{m}[/yellow]"),
         "error": lambda m: console.print(f"[red]{m}[/red]")}.get(level, console.print)(text)

    ok(f"interception up — guest proxy -> {to_host}:{to_port} ({inst.get('name')}); Ctrl-C to stop")
    rc = _amain(wsbridge.run_tunnel(c, inst["uuid"], to_host, to_port, log))
    if rc:
        raise typer.Exit(rc)


def _is_android(inst: dict) -> bool:
    return inst.get("platform") == "android" or inst.get("provider") in _ANDROID


# -- live viewers (internal; reached via `ui`) ----------------------------
def _scrcpy_view(ctx: typer.Context, selector: str):
    """Bridge adb locally, then launch scrcpy against it (Android)."""
    inst = _resolve(ctx, selector)

    def run_local(port: int) -> bool:
        serial = f"127.0.0.1:{port}"
        viewers.adb_connect(serial)
        return viewers.run_scrcpy(serial)

    _amain(_bridge_and_view(cfg(ctx), inst["uuid"], "adb", run_local))


def _vnc_view(ctx: typer.Context, selector: str):
    """Bridge the guest's VNC (RFB) locally and open a viewer (iOS VM)."""
    inst = _resolve(ctx, selector)
    if not inst.get("vnc") and inst.get("platform") != "ios":
        raise fail(f"{inst.get('name')} has no live screen. Try `orchard screenshot`.")
    password = (inst.get("vnc") or {}).get("password", "alpine")

    def run_local(port: int) -> bool:
        return viewers.launch_vnc("127.0.0.1", port, password)

    _amain(_bridge_and_view(cfg(ctx), inst["uuid"], "vnc", run_local))


# -- screen (auto) --------------------------------------------------------
def _webrtc_view(ctx: typer.Context, inst: dict) -> None:
    """Print the control-plane WebRTC signaling URL and try to open a browser
    player. WebRTC's peer is the browser, so the CLI hands off the URL rather
    than decoding frames itself."""
    url = wsbridge.raw_ws_url(cfg(ctx), f"ws/sandboxes/{inst['uuid']}/screen/webrtc")
    ok(f"WebRTC signaling URL for {inst.get('name')}:")
    console.print(f"  {url}")
    if not viewers.open_webrtc_player(url):
        console.print("  Open this sandbox in the Orchard console to watch it, or paste the URL "
                      "into the standalone player (agent/orchard_agent/webrtc_player.html).")


def connect(ctx: typer.Context, selector: str,
            listen: str = typer.Option("127.0.0.1:5555", "--listen", help="local host:port")):
    """Forward the device's native debug transport to localhost. For Android this
    bridges adb (then `adb connect <listen>`); iOS sandboxes have no adb bridge."""
    inst = _resolve(ctx, selector)
    if inst.get("provider") not in _ANDROID:
        raise fail("iOS sandboxes have no adb bridge — use `orchard shell` or `orchard vnc`")
    return adb(ctx, selector, listen)


def ui(ctx: typer.Context, selector: str,
       webrtc: bool = typer.Option(False, "--webrtc",
                                   help="Force the browser/WebRTC player.")):
    """Open the device's live screen, auto-picking the viewer for the platform
    (scrcpy for Android, VNC for an iOS VM, a browser player otherwise)."""
    inst = _resolve(ctx, selector)
    if webrtc:
        return _webrtc_view(ctx, inst)
    if _is_android(inst):
        return _scrcpy_view(ctx, selector)
    if inst.get("vnc") or inst.get("platform") == "ios":
        return _vnc_view(ctx, selector)
    # anything else: one-shot screenshot.
    _save_screenshot(ctx, inst, None)


def _save_screenshot(ctx: typer.Context, inst: dict, output: str | None) -> None:
    """Fetch the sandbox's screenshot and write it to `output` (or a temp file)."""
    import tempfile
    from pathlib import Path
    with client(ctx) as c:
        png = c.get_content(f"/sandboxes/{inst['uuid']}/screenshot")
    dest = Path(output) if output else Path(tempfile.gettempdir()) / f"orchard-{inst['uuid'][:8]}.png"
    dest.write_bytes(png)
    ok(f"saved screenshot to {dest}")
    if sys.platform == "darwin":
        __import__("subprocess").run(["open", str(dest)], check=False)


def screenshot(ctx: typer.Context, selector: str,
               output: str = typer.Option(None, "-o", "--output",
                                           help="Write the PNG/JPEG here (default: a temp file).")):
    """Save a one-shot screenshot of any sandbox (device or simulator)."""
    _save_screenshot(ctx, _resolve(ctx, selector), output)


def _amain(coro) -> int:
    """Run an async flow, treating Ctrl-C as a clean stop."""
    try:
        return asyncio.run(coro) or 0
    except KeyboardInterrupt:
        console.print("stopped")
        return 0


# -- back-compat entry points (orchard-adb / orchard-tunnel) --------------
def _legacy_config(args) -> Config:
    url = args.url or os.environ.get("ORCHARD_API_URL") or os.environ.get("ORCHARD_URL")
    token = args.token or os.environ.get("ORCHARD_API_KEY")
    if not url or not token:
        sys.exit("set --url/$ORCHARD_API_URL and --token/$ORCHARD_API_KEY")
    return Config(url=url, token=token, org=args.org, ws=getattr(args, "ws", None))


def adb_entry() -> None:
    p = argparse.ArgumentParser(prog="orchard-adb", description="Bridge a sandbox's adb locally.")
    p.add_argument("--url", default=None)
    p.add_argument("--instance", required=True, help="sandbox uuid")
    p.add_argument("--token", default=None)
    p.add_argument("--org", default=None)
    p.add_argument("--ws", default=None)
    p.add_argument("--listen", default="127.0.0.1:5555")
    args = p.parse_args()
    c = _legacy_config(args)
    host, _, port = args.listen.rpartition(":")

    def make_ws():
        return wsbridge.connect(wsbridge.ws_url(c, args.instance, "adb"))

    async def go():
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        ready.add_done_callback(
            lambda f: print(f"adb bridge up — adb connect {host}:{f.result()}"))
        await wsbridge.serve_local(host, int(port), make_ws, ready)

    _amain(go())


def tunnel_entry() -> None:
    p = argparse.ArgumentParser(prog="orchard-tunnel", description="Reverse-tunnel a local proxy.")
    p.add_argument("--url", default=None)
    p.add_argument("--instance", required=True, help="sandbox uuid")
    p.add_argument("--token", default=None)
    p.add_argument("--org", default=None)
    p.add_argument("--to", default="127.0.0.1:8080")
    args = p.parse_args()
    c = _legacy_config(args)
    to_host, _, to_port = args.to.rpartition(":")
    rc = _amain(wsbridge.run_tunnel(c, args.instance, to_host, int(to_port),
                                    lambda level, text: print(f"[{level}] {text}")))
    sys.exit(rc)
