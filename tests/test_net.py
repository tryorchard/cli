"""`orchard screenshot` fetches the sandbox PNG and writes it to a file."""
from typer.testing import CliRunner

from orchard import cli as climod
from orchard import cmd_net

_PNG = b"\x89PNG\r\n\x1a\n" + b"fake"


class FakeClient:
    def __init__(self):
        self.paths = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_content(self, path):
        self.paths.append(path)
        return _PNG


def test_screenshot_writes_file(monkeypatch, tmp_path):
    fc = FakeClient()
    monkeypatch.setattr(cmd_net, "client", lambda ctx: fc)
    monkeypatch.setattr(cmd_net, "resolve", lambda c, sel: {"uuid": "U", "name": "dev"})
    out = tmp_path / "shot.png"
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t",
                     "screenshot", "dev", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert fc.paths == ["/sandboxes/U/screenshot"]
    assert out.read_bytes() == _PNG
