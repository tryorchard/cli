"""`orchard input` verbs resolve a selector and POST the control endpoint."""
from typer.testing import CliRunner

from orchard import cli as climod
from orchard import cmd_input


class FakeClient:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def post(self, path, json=None):
        self.calls.append((path, json))
        return {}


def _invoke(monkeypatch, *args):
    fc = FakeClient()
    monkeypatch.setattr(cmd_input, "client", lambda ctx: fc)
    monkeypatch.setattr(cmd_input, "resolve", lambda c, sel: {"uuid": "U", "name": "dev"})
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t", "input", *args])
    assert res.exit_code == 0, res.output
    return fc.calls


def test_tap(monkeypatch):
    assert _invoke(monkeypatch, "tap", "dev", "540", "1200") == [
        ("/sandboxes/U/control", {"action": "tap", "x": 540, "y": 1200})]


def test_swipe(monkeypatch):
    assert _invoke(monkeypatch, "swipe", "dev", "1", "2", "3", "4", "--ms", "120") == [
        ("/sandboxes/U/control", {"action": "swipe", "x1": 1, "y1": 2, "x2": 3, "y2": 4, "ms": 120})]


def test_key_text_taptext_launch(monkeypatch):
    assert _invoke(monkeypatch, "key", "dev", "home")[0][1] == {"action": "key", "name": "home"}
    assert _invoke(monkeypatch, "text", "dev", "hello")[0][1] == {"action": "text", "text": "hello"}
    assert _invoke(monkeypatch, "tap-text", "dev", "OK")[0][1] == {"action": "tap_text", "text": "OK"}
    assert _invoke(monkeypatch, "launch", "dev", "com.x")[0][1] == {"action": "launch", "app": "com.x"}


def test_launch_intent(monkeypatch):
    body = _invoke(monkeypatch, "launch-intent", "dev", "com.x", ".Main",
                   "-a", "android.intent.action.VIEW", "-d", "https://x", "-e", "k=v", "-e", "n=2")[0][1]
    assert body == {"action": "launch_intent", "package": "com.x", "component": ".Main",
                    "intent_action": "android.intent.action.VIEW", "data": "https://x",
                    "extras": {"k": "v", "n": "2"}}


def test_launch_intent_minimal(monkeypatch):
    assert _invoke(monkeypatch, "launch-intent", "dev", "com.x", ".Main")[0][1] == {
        "action": "launch_intent", "package": "com.x", "component": ".Main"}
