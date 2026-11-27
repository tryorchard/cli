from orchard import viewers


def test_run_scrcpy_falls_back_when_absent(monkeypatch, capsys):
    monkeypatch.setattr(viewers.shutil, "which", lambda *a: None)
    assert viewers.run_scrcpy("127.0.0.1:5555") is False
    out = capsys.readouterr().out
    assert "scrcpy not found" in out and "127.0.0.1:5555" in out


def test_run_scrcpy_launches_when_present(monkeypatch):
    monkeypatch.setattr(viewers.shutil, "which", lambda *a: "/usr/bin/scrcpy")
    seen = {}
    monkeypatch.setattr(viewers.subprocess, "run",
                        lambda argv, **kw: seen.setdefault("argv", argv))
    assert viewers.run_scrcpy("127.0.0.1:5555") is True
    assert seen["argv"] == ["/usr/bin/scrcpy", "-s", "127.0.0.1:5555"]


def test_adb_connect_without_adb_returns_false(monkeypatch, capsys):
    monkeypatch.setattr(viewers.shutil, "which", lambda *a: None)
    assert viewers.adb_connect("127.0.0.1:5555") is False
    assert "adb not found" in capsys.readouterr().out


def test_launch_vnc_prints_address_when_no_viewer(monkeypatch, capsys):
    monkeypatch.setattr(viewers.shutil, "which", lambda *a: None)
    monkeypatch.setattr(viewers.sys, "platform", "linux")
    assert viewers.launch_vnc("127.0.0.1", 5901, "alpine") is False
    out = capsys.readouterr().out
    assert "vnc://127.0.0.1:5901" in out and "alpine" in out


def test_open_webrtc_player_prefills_and_opens(monkeypatch, tmp_path):
    import tempfile
    import webbrowser
    from pathlib import Path

    from orchard import viewers

    player = tmp_path / "player.html"
    player.write_text('<input id="url" value="ws://OLD">')
    monkeypatch.setenv("ORCHARD_WEBRTC_PLAYER", str(player))
    seen = {}
    monkeypatch.setattr(webbrowser, "open", lambda uri: seen.update(uri=uri) or True)

    assert viewers.open_webrtc_player("ws://NEW?token=x") is True
    out = (Path(tempfile.gettempdir()) / "orchard-webrtc-player.html").read_text()
    assert 'value="ws://NEW?token=x"' in out
    assert seen["uri"].startswith("file://")


def test_open_webrtc_player_missing_returns_false(monkeypatch):
    from orchard import viewers
    monkeypatch.setenv("ORCHARD_WEBRTC_PLAYER", "/no/such/player.html")
    assert viewers.open_webrtc_player("ws://x") is False
