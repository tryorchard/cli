"""`orchard debugger` verbs hit /debugger; `orchard gdb` bridges the gdb suffix."""
from typer.testing import CliRunner

from orchard import cli as climod
from orchard import cmd_debugger, cmd_net


class FakeClient:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, path):
        self.calls.append(("GET", path, None))
        return {"installed": True, "running": True, "port": 10086}

    def post(self, path, json=None):
        self.calls.append(("POST", path, json))
        return {"ok": True}


def _invoke(monkeypatch, *args):
    fc = FakeClient()
    monkeypatch.setattr(cmd_debugger, "client", lambda ctx: fc)
    monkeypatch.setattr(cmd_debugger, "resolve", lambda c, sel: {"uuid": "U", "name": "dev"})
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t", "debugger", *args])
    assert res.exit_code == 0, res.output
    return fc.calls, res.output


def test_status_is_get(monkeypatch):
    calls, _ = _invoke(monkeypatch, "status", "dev")
    assert calls == [("GET", "/sandboxes/U/debugger", None)]


def test_install_and_start(monkeypatch):
    assert _invoke(monkeypatch, "install", "dev")[0][0] == (
        "POST", "/sandboxes/U/debugger", {"action": "install"})
    assert _invoke(monkeypatch, "start", "dev", "-p", "com.x")[0][0] == (
        "POST", "/sandboxes/U/debugger", {"action": "start", "process": "com.x"})


def test_gdb_bridges_the_gdb_suffix(monkeypatch):
    seen = {}

    async def fake_serve(host, port, make_ws, ready, *a, **k):
        make_ws()                 # triggers ws_url so we can inspect the suffix
        ready.set_result(port or 4321)

    monkeypatch.setattr(cmd_net, "_resolve",
                        lambda ctx, sel: {"uuid": "U", "name": "dev", "provider": "cuttlefish"})
    monkeypatch.setattr(cmd_net.wsbridge, "ws_url",
                        lambda cfg, uuid, suffix, **ex: seen.update(uuid=uuid, suffix=suffix) or "ws://x")
    monkeypatch.setattr(cmd_net.wsbridge, "connect", lambda url: object())
    monkeypatch.setattr(cmd_net.wsbridge, "serve_local", fake_serve)
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t",
                     "gdb", "dev", "--listen", "127.0.0.1:1234"])
    assert res.exit_code == 0, res.output
    assert seen == {"uuid": "U", "suffix": "gdb"}
