"""Shared WebSocket plumbing for the live channels (adb, tunnel, vnc, scrcpy).

Every per-sandbox channel is `wss?://host/ws/sandboxes/<uuid>/<suffix>` with the
API key + org/ws as query params (browsers can't set WS headers, so neither do
we). Frames are relayed byte-for-byte; the binary/text decision is the agent's.
"""
from __future__ import annotations

import asyncio
import json
from urllib.parse import urlencode

import websockets

from .config import Config


def raw_ws_url(cfg: Config, path: str, **extra) -> str:
    """A control-plane WS URL for any path (e.g. ``ws/remote/<pk>/shell``), with
    the API key + org/ws as query params."""
    q = {"token": cfg.token}
    if cfg.org:
        q["org"] = cfg.org
    if cfg.ws:
        q["ws"] = cfg.ws
    q.update({k: v for k, v in extra.items() if v is not None})
    return f"{cfg.ws_base}/{path.lstrip('/')}?{urlencode(q)}"


def ws_url(cfg: Config, uuid: str, suffix: str, **extra) -> str:
    return raw_ws_url(cfg, f"ws/sandboxes/{uuid}/{suffix}", **extra)


def connect(url: str):
    """A websockets client connection with the raw-transport settings every
    binary channel needs (no frame-size cap, bounded handshake)."""
    return websockets.connect(url, max_size=None, open_timeout=15)


async def pump(ws, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Bidirectional byte bridge between a local TCP stream and a WS. Lifted from
    the original orchard_adb bridge; reused by adb, vnc and tunnel-data."""
    async def to_ws() -> None:
        try:
            while chunk := await reader.read(65536):
                await ws.send(chunk)
        except Exception:
            pass
        finally:
            await ws.close()

    async def to_local() -> None:
        try:
            async for msg in ws:
                writer.write(msg if isinstance(msg, (bytes, bytearray)) else msg.encode())
                await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
            except Exception:
                pass

    await asyncio.gather(to_ws(), to_local(), return_exceptions=True)


async def serve_local(host: str, port: int, make_ws,
                      ready: asyncio.Future | None = None,
                      stop: asyncio.Event | None = None) -> None:
    """Listen on host:port; bridge each accepted TCP connection to a fresh WS
    from `make_ws()`. If `port` is 0 the OS picks one; the bound port is
    delivered via `ready`. Runs until `stop` is set, else forever."""
    async def handle(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        try:
            ws = await make_ws()
        except Exception:
            w.close()
            return
        async with ws:
            await pump(ws, r, w)

    server = await asyncio.start_server(handle, host, port)
    bound = server.sockets[0].getsockname()[1]
    if ready is not None and not ready.done():
        ready.set_result(bound)
    async with server:
        if stop is not None:
            await stop.wait()
        else:
            await server.serve_forever()


async def _read_head(ws) -> tuple[bytes, bytes]:
    """Read WS frames until the end of an HTTP request head; return (head, rest).
    Bounded so a non-HTTP stream can't grow the buffer unbounded."""
    buf = bytearray()
    while b"\r\n\r\n" not in buf:
        if len(buf) > 65536:
            raise ValueError("proxy request head too large")
        m = await ws.recv()
        buf.extend(m if isinstance(m, (bytes, bytearray)) else m.encode())
    i = buf.index(b"\r\n\r\n") + 4
    return bytes(buf[:i]), bytes(buf[i:])


def _proxy_dest(first: bytes) -> tuple[str, int, bytes | None]:
    """Parse an HTTP proxy request line. Returns (host, port, rewritten_first):
    rewritten_first is None for CONNECT (raw-tunnel after a 200), else the
    origin-form request line to send upstream. Raises ValueError if unparseable."""
    parts = first.split(b" ")
    if len(parts) < 3:
        raise ValueError("bad request line")
    method, target, ver = parts[0], parts[1], parts[2]
    if method.upper() == b"CONNECT":
        host, _, port = target.rpartition(b":")
        if not host:
            raise ValueError("bad CONNECT target")
        return host.decode("latin1"), int(port or b"443"), None
    from urllib.parse import urlsplit
    u = urlsplit(target.decode("latin1"))
    if not u.hostname:
        raise ValueError("not an absolute-form request")
    path = (u.path or "/") + (f"?{u.query}" if u.query else "")
    return u.hostname, (u.port or 80), b" ".join([method, path.encode("latin1"), ver])


async def _egress(ws, log) -> None:
    """Act as the egress for one guest connection: read it as an HTTP(S) proxy
    request and dial the real destination from THIS machine, so the device reaches
    anything we can. CONNECT (HTTPS) and absolute-form (plain HTTP) are handled.

    ponytail: one destination per connection — correct for CONNECT/HTTPS (the
    common case) and a single plain-HTTP request; cross-host keep-alive reuse on a
    plain-HTTP connection would need per-request re-parsing (rare on mobile)."""
    head, rest = await _read_head(ws)
    first, _, _ = head.partition(b"\r\n")
    try:
        host, port, rewritten = _proxy_dest(first)
    except ValueError as e:
        log("warn", f"ignored a non-proxy stream: {e}")
        return
    reader, writer = await asyncio.open_connection(host, port)
    if rewritten is None:                       # CONNECT: ack, then raw-tunnel
        await ws.send(b"HTTP/1.1 200 Connection established\r\n\r\n")
        if rest:
            writer.write(rest); await writer.drain()
    else:                                        # plain HTTP: origin-form head + rest of head + body
        writer.write(rewritten + head[len(first):] + rest)
        await writer.drain()
    await pump(ws, reader, writer)


async def run_tunnel(cfg: Config, uuid: str, to_host: str | None, to_port: int, log,
                     reverse_port: int | None = None) -> int:
    """Hold the reverse-tunnel control channel open; for each `open{sid}` the guest
    makes, bridge a data channel. With `to_host`, every stream is forwarded to that
    one local proxy (e.g. Burp). Without it (egress mode), each stream is served as
    an HTTP(S) proxy request and dialed to its real destination from this machine —
    a full tunnel: the device reaches anything we can. `reverse_port` turns it into a
    raw port-forward: the agent `adb reverse`s that device port into the tunnel, and
    each stream is relayed straight to `to_host:to_port`. `log(level, text)` prints."""
    egress = not to_host
    tasks: set[asyncio.Task] = set()

    async def data(sid: str) -> None:
        try:
            async with connect(ws_url(cfg, uuid, "tunnel/data", sid=sid)) as ws:
                if egress:
                    await _egress(ws, log)
                else:
                    reader, writer = await asyncio.open_connection(to_host, to_port)
                    await pump(ws, reader, writer)
        except Exception as e:  # a single stream failing must not kill the tunnel
            log("warn", f"stream {sid[:8]} ended: {e}")

    ready = False
    async with connect(ws_url(cfg, uuid, "tunnel", reverse_port=reverse_port)) as control:
        async for raw in control:
            try:
                msg = json.loads(raw)
            except Exception:
                # Not our protocol: the control plane injects plain-text notices with no
                # "t". Surface them instead of silently dropping (that hid real errors).
                if raw and raw.strip():
                    log("warn", raw.strip()[:300])
                continue
            t = msg.get("t")
            if t == "ready":
                ready = True
                log("ok", f"tunnel up — guest proxy → {msg.get('proxy_target')}")
                if egress:
                    log("ok", "egress mode — the device reaches anything this machine can (localhost + LAN + internet)")
                if msg.get("proxy_applied") is False:
                    log("warn", "set the guest's proxy manually to the target above")
            elif t == "open":
                task = asyncio.create_task(data(msg["sid"]))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            elif t == "warn":
                log("warn", msg.get("detail", ""))
            elif t == "error":
                log("error", msg.get("detail", "tunnel refused"))
                return 1
            elif t == "close":
                log("ok", "tunnel closed by server")
                return 0
            elif msg.get("text"):
                # A control-plane notice ({source,text}) with no "t" — e.g. the agent was
                # unreachable. Show it; an "unreachable"/error reads as a failure.
                text = str(msg["text"])
                log("error" if ("unreachable" in text or "error" in text.lower()) else "warn", text)
    # The control channel closed without a "close" frame: before "ready" means the node
    # agent refused/closed it; after means the tunnel dropped. Don't exit 0 silently.
    if not ready:
        log("error", "the tunnel closed before it was ready — the node agent refused or crashed on it")
        return 1
    log("warn", "tunnel connection closed")
    return 0


if __name__ == "__main__":  # self-check: `python -m orchard.wsbridge`
    assert _proxy_dest(b"CONNECT example.com:443 HTTP/1.1") == ("example.com", 443, None)
    assert _proxy_dest(b"CONNECT h:8443 HTTP/1.1") == ("h", 8443, None)
    assert _proxy_dest(b"GET http://x.test:8080/a?b=1 HTTP/1.1") == ("x.test", 8080, b"GET /a?b=1 HTTP/1.1")
    assert _proxy_dest(b"GET http://x.test/ HTTP/1.1") == ("x.test", 80, b"GET / HTTP/1.1")
    for bad in (b"garbage", b"CONNECT  HTTP/1.1"):
        try:
            _proxy_dest(bad); raise SystemExit(f"expected ValueError for {bad!r}")
        except ValueError:
            pass
    print("wsbridge self-check ok")
