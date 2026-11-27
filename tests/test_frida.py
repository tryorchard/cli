"""`orchard frida` verbs resolve a selector and hit the /frida endpoint."""
from typer.testing import CliRunner

from orchard import cli as climod
from orchard import cmd_frida


class FakeClient:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, path):
        self.calls.append(("GET", path, None))
        return {"installed": True, "running": True, "version": "17.0", "port": 27042}

    def post(self, path, json=None):
        self.calls.append(("POST", path, json))
        return {"ok": True, "messages": ["hello"], "stage": "done"}


def _invoke(monkeypatch, *args):
    fc = FakeClient()
    monkeypatch.setattr(cmd_frida, "client", lambda ctx: fc)
    monkeypatch.setattr(cmd_frida, "resolve", lambda c, sel: {"uuid": "U", "name": "dev"})
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t", "frida", *args])
    assert res.exit_code == 0, res.output
    return fc.calls, res.output


def test_status_is_get(monkeypatch):
    calls, _ = _invoke(monkeypatch, "status", "dev")
    assert calls == [("GET", "/sandboxes/U/frida", None)]


def test_lifecycle_actions(monkeypatch):
    assert _invoke(monkeypatch, "install", "dev")[0][0] == ("POST", "/sandboxes/U/frida", {"action": "install"})
    assert _invoke(monkeypatch, "start", "dev")[0][0] == ("POST", "/sandboxes/U/frida", {"action": "start"})
    assert _invoke(monkeypatch, "stop", "dev")[0][0] == ("POST", "/sandboxes/U/frida", {"action": "stop"})


def test_verify(monkeypatch):
    calls, out = _invoke(monkeypatch, "verify", "dev", "-p", "SpringBoard")
    assert calls[0] == ("POST", "/sandboxes/U/frida", {"action": "verify", "process": "SpringBoard"})
    assert "hello" in out


def test_inject_reads_script_file(monkeypatch, tmp_path):
    js = tmp_path / "s.js"
    js.write_text("console.log(1)")
    calls, out = _invoke(monkeypatch, "inject", "dev", str(js), "-p", "com.x", "-t", "9")
    assert calls[0] == ("POST", "/sandboxes/U/frida",
                        {"action": "inject", "script": "console.log(1)", "process": "com.x", "timeout": 9.0})
    assert "hello" in out


class FakeWS:
    """A minimal async websocket: records sends, then yields canned frames."""

    def __init__(self, frames):
        self.frames = frames
        self.sent = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send(self, data):
        self.sent.append(data)

    def __aiter__(self):
        self._it = iter(self.frames)
        return self

    async def __anext__(self):
        try:
            return next(self._it)
        except StopIteration:
            raise StopAsyncIteration


def test_stream_sends_script_first_and_renders(monkeypatch, tmp_path):
    js = tmp_path / "hook.js"
    js.write_text("send({a:1})")
    import json as _json
    ws = FakeWS([_json.dumps({"type": "orchard", "payload": "attached to com.x (pid 42)"}),
                 _json.dumps({"type": "send", "payload": {"a": 1}}),
                 _json.dumps({"type": "log", "level": "info", "payload": "hi"})])
    seen = {}
    monkeypatch.setattr(cmd_frida, "client", lambda ctx: FakeClient())
    monkeypatch.setattr(cmd_frida, "resolve", lambda c, sel: {"uuid": "U", "name": "dev"})
    monkeypatch.setattr(cmd_frida.wsbridge, "ws_url",
                        lambda cfg, uuid, suffix, **ex: seen.update(uuid=uuid, suffix=suffix, **ex) or "ws://x")
    monkeypatch.setattr(cmd_frida.wsbridge, "connect", lambda url: ws)
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t",
                     "frida", "stream", "dev", str(js), "-p", "com.x"])
    assert res.exit_code == 0, res.output
    assert seen == {"uuid": "U", "suffix": "frida/stream", "process": "com.x", "timeout": 0.0}
    assert ws.sent == ["send({a:1})"]          # script sent as the first frame
    assert "attached to com.x" in res.output and "hi" in res.output
