import pytest

from orchard.config import Config, from_env


def test_ws_base_maps_https_to_wss():
    assert Config("https://h.example/x", "t").ws_base == "wss://h.example"
    assert Config("http://h.example:8000", "t").ws_base == "ws://h.example:8000"


def test_api_base_strips_trailing_slash():
    assert Config("https://h/", "t").api_base == "https://h/api"


def test_flag_beats_env(monkeypatch):
    monkeypatch.setenv("ORCHARD_API_URL", "https://env")
    monkeypatch.setenv("ORCHARD_API_KEY", "orc_env")
    cfg = from_env("https://flag", "orc_flag", None, None, False)
    assert (cfg.url, cfg.token) == ("https://flag", "orc_flag")


def test_legacy_url_alias(monkeypatch):
    monkeypatch.delenv("ORCHARD_API_URL", raising=False)
    monkeypatch.setenv("ORCHARD_URL", "https://legacy")
    monkeypatch.setenv("ORCHARD_API_KEY", "orc_x")
    cfg = from_env(None, None, None, None, False)
    assert cfg.url == "https://legacy"


def test_missing_credentials_returns_none(monkeypatch):
    for k in ("ORCHARD_API_URL", "ORCHARD_URL", "ORCHARD_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert from_env(None, None, None, None, False) is None
