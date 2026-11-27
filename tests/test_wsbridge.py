import asyncio
from urllib.parse import parse_qs, urlsplit

import pytest

from orchard import wsbridge
from orchard.config import Config


def test_ws_url_carries_auth_and_extra():
    cfg = Config("https://h.example", "orc_k", org="acme", ws="default")
    url = wsbridge.ws_url(cfg, "UU", "screen/stream", source="scrcpy")
    parts = urlsplit(url)
    assert parts.scheme == "wss" and parts.netloc == "h.example"
    assert parts.path == "/ws/sandboxes/UU/screen/stream"
    q = parse_qs(parts.query)
    assert q["token"] == ["orc_k"] and q["org"] == ["acme"]
    assert q["ws"] == ["default"] and q["source"] == ["scrcpy"]


def test_ws_url_omits_unset_extra():
    cfg = Config("http://h", "t")
    q = parse_qs(urlsplit(wsbridge.ws_url(cfg, "U", "adb", sid=None)).query)
    assert "sid" not in q and "org" not in q


class _FakeWS:
    def __init__(self, incoming):
        self.sent = []
        self._in = list(incoming)
        self.closed = False

    async def send(self, d):
        self.sent.append(d)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._in:
            return self._in.pop(0)
        raise StopAsyncIteration

    async def close(self):
        self.closed = True


class _FakeWriter:
    def __init__(self):
        self.buf = bytearray()

    def write(self, d):
        self.buf += d

    async def drain(self):
        pass

    def close(self):
        pass


def test_pump_bridges_both_directions():
    async def go():
        reader = asyncio.StreamReader()
        reader.feed_data(b"up-bytes")
        reader.feed_eof()
        ws = _FakeWS([b"down-1", b"down-2"])
        writer = _FakeWriter()
        await wsbridge.pump(ws, reader, writer)
        return ws, writer

    ws, writer = asyncio.run(go())
    assert ws.sent == [b"up-bytes"]          # local -> ws
    assert bytes(writer.buf) == b"down-1down-2"   # ws -> local
    assert ws.closed
