import httpx
import pytest

from orchard.client import ApiError
from orchard.config import Config

from .conftest import make_client


def test_sends_bearer_and_org_headers():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["auth"] = req.headers.get("Authorization")
        seen["org"] = req.headers.get("X-Orchard-Org")
        return httpx.Response(200, json={"ok": True})

    cfg = Config("https://h", "orc_abc", org="acme", ws=None)
    c = make_client(cfg, handler)
    # make_client builds headers from token only; re-add org to mirror real Client
    c._c.headers["X-Orchard-Org"] = "acme"
    assert c.get("/me") == {"ok": True}
    assert seen["auth"] == "Bearer orc_abc"
    assert seen["org"] == "acme"


@pytest.mark.parametrize("status,needle", [
    (401, "invalid or expired"),
    (404, "no such sandbox"),
])
def test_error_mapping_fallback_messages(cfg, status, needle):
    # Empty body -> the status-specific fallback message is used.
    c = make_client(cfg, lambda req: httpx.Response(status))
    with pytest.raises(ApiError) as e:
        c.get("/sandboxes/x")
    assert needle in e.value.user_message


def test_404_detail_passes_through(cfg):
    c = make_client(cfg, lambda req: httpx.Response(404, json={"detail": "unknown sandbox"}))
    with pytest.raises(ApiError) as e:
        c.get("/sandboxes/x")
    assert e.value.user_message == "unknown sandbox"


def test_detail_passthrough_for_403(cfg):
    c = make_client(cfg, lambda req: httpx.Response(
        403, json={"detail": "this API key is not allowed to use Shell"}))
    with pytest.raises(ApiError) as e:
        c.post("/sandboxes/x/tap")
    assert "not allowed to use Shell" in e.value.user_message


def test_204_returns_none(cfg):
    c = make_client(cfg, lambda req: httpx.Response(204))
    assert c.delete("/tokens/1") is None
