import httpx
import pytest

from orchard import selector
from orchard.selector import SelectorError, resolve, resolve_all

from .conftest import make_client

INSTANCES = {
    "instances": [
        {"uuid": "a31eba21-953b-4184-8ed7-5cf3bd062615", "name": "cuttlefish",
         "display_name": "cuttlefish", "tag": "payments", "node": "proxmox-droid"},
        {"uuid": "2609ff67-a5ae-4475-b212-08030f517379", "name": "pixel",
         "display_name": "pixel", "tag": "payments", "node": "local-linux"},
        {"uuid": "6acc3ef4-2457-4467-a3bb-13778f64f326", "name": "spare",
         "display_name": "spare", "tag": "", "node": "local-linux"},
        {"name": "remote-x", "uuid": None, "tag": ""},   # no uuid -> excluded
    ]
}


@pytest.fixture
def client(cfg):
    return make_client(cfg, lambda req: httpx.Response(200, json=INSTANCES))


def test_exact_uuid(client):
    assert resolve(client, "a31eba21-953b-4184-8ed7-5cf3bd062615")["name"] == "cuttlefish"


def test_uuid_prefix(client):
    assert resolve(client, "2609ff67")["name"] == "pixel"


def test_exact_name(client):
    assert resolve(client, "spare")["uuid"].startswith("6acc3ef4")


def test_no_match_raises(client):
    with pytest.raises(SelectorError):
        resolve(client, "nope")


def test_ambiguous_tag_is_error_for_single(client):
    with pytest.raises(SelectorError) as e:
        resolve(client, "payments")          # two sandboxes carry this tag
    assert "2" in str(e.value)


def test_tag_resolve_all_returns_many(client):
    assert len(resolve_all(client, "payments")) == 2


def test_rows_without_uuid_are_excluded(client):
    # "remote-x" has no uuid; it must never be a candidate.
    assert resolve_all(client, "remote-x") == []
