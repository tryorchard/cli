import httpx
import pytest

from orchard.client import Client
from orchard.config import Config


@pytest.fixture
def cfg():
    return Config(url="https://orchard.example.com", token="orc_test", org=None, ws=None)


def make_client(cfg, handler) -> Client:
    """A Client whose httpx transport is a MockTransport running `handler`."""
    c = Client.__new__(Client)
    c.cfg = cfg
    c._c = httpx.Client(base_url=cfg.api_base,
                        headers={"Authorization": f"Bearer {cfg.token}"},
                        transport=httpx.MockTransport(handler))
    return c
