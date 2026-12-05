"""`orchard remote` verbs hit the right /remote endpoints and resolve refs."""
from typer.testing import CliRunner

from orchard import cli as climod
from orchard import cmd_remote


class FakeClient:
    def __init__(self, rows=None):
        self.calls = []
        self.rows = rows or []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, path, **kw):
        self.calls.append(("GET", path, kw.get("params")))
        if path == "/instances":
            return {"instances": self.rows}
        if path == "/credentials":
            return []
        if path.endswith("/metrics"):
            return {"state": "running", "cpu_pct": 2.5, "mem_used_mb": 10}
        return {"record_id": 1, "name": "box"}

    def get_content(self, path, **kw):
        self.calls.append(("GETC", path, kw.get("params")))
        return b"filedata"

    def post(self, path, json=None):
        self.calls.append(("POST", path, json))
        return {"record_id": 7, "id": 3}

    def delete(self, path, **kw):
        self.calls.append(("DELETE", path, None))
        return None

    def post_files(self, path, files, data=None, timeout=None, progress=None):
        self.calls.append(("POSTF", path, data))
        if progress:
            progress(4)
        return {"path": "/root/x", "size": 4}


def _invoke(monkeypatch, *args, rows=None):
    fc = FakeClient(rows=rows)
    monkeypatch.setattr(cmd_remote, "client", lambda ctx: fc)
    res = CliRunner().invoke(
        climod.app, ["--url", "https://x", "--token", "orc_t", "remote", *args])
    assert res.exit_code == 0, res.output
    return fc.calls, res.output


def test_create(monkeypatch):
    calls, out = _invoke(monkeypatch, "create", "modal", "box",
                         "--image", "python:3.12-slim", "--ttl", "30", "--cpu", "2")
    assert calls[0] == ("POST", "/remote/create",
                        {"provider": "modal", "name": "box", "image": "python:3.12-slim",
                         "cpu": 2, "ttl_minutes": 30})


UU = "11111111-1111-1111-1111-111111111111"


def test_lifecycle_by_uuid(monkeypatch):
    # A raw uuid passes straight through (no lookup round-trip).
    assert _invoke(monkeypatch, "stop", UU)[0][0] == ("POST", f"/remote/{UU}/stop", None)
    assert _invoke(monkeypatch, "start", UU)[0][0] == ("POST", f"/remote/{UU}/start", None)
    assert _invoke(monkeypatch, "rm", UU)[0][0] == ("DELETE", f"/remote/{UU}", None)


def test_ls_filters_remote(monkeypatch):
    rows = [{"location": "remote", "record_id": 3, "name": "box", "provider": "modal",
             "runtime": {"state": "running"}, "image": "x"}]
    calls, out = _invoke(monkeypatch, "ls", rows=rows)
    assert calls[0] == ("GET", "/instances", None)
    assert "box" in out


def test_metrics(monkeypatch):
    calls, out = _invoke(monkeypatch, "metrics", UU)
    assert calls[0] == ("GET", f"/remote/{UU}/metrics", None)
    assert "cpu_pct" in out or "2.5" in out


def test_pull_writes_file(monkeypatch, tmp_path):
    out_path = tmp_path / "got.bin"
    calls, _ = _invoke(monkeypatch, "pull", UU, "/root/note.txt", "-o", str(out_path))
    assert calls[0] == ("GETC", f"/remote/{UU}/files/download", {"path": "/root/note.txt"})
    assert out_path.read_bytes() == b"filedata"


def test_push(monkeypatch, tmp_path):
    f = tmp_path / "up.txt"
    f.write_text("hi")
    calls, _ = _invoke(monkeypatch, "push", UU, str(f), "/root/up.txt")
    assert calls[0] == ("POSTF", f"/remote/{UU}/files", {"path": "/root/up.txt"})


def test_resolve_by_name(monkeypatch):
    rows = [{"location": "remote", "record_id": 9, "uuid": UU, "name": "mybox", "id": "modal:mybox"}]
    calls, _ = _invoke(monkeypatch, "stop", "mybox", rows=rows)
    assert ("GET", "/instances", None) in calls             # looked up to resolve the name
    assert ("POST", f"/remote/{UU}/stop", None) in calls    # ... then acted on the uuid


def test_sync(monkeypatch):
    calls, out = _invoke(monkeypatch, "sync")
    assert calls[0] == ("POST", "/remote/sync", None)
    assert "adopted" in out


def test_cred_add(monkeypatch):
    calls, _ = _invoke(monkeypatch, "cred", "add", "modal", "tokid:toksecret", "--label", "mine")
    assert calls[0] == ("POST", "/credentials",
                        {"provider": "modal", "key": "tokid:toksecret", "label": "mine"})
