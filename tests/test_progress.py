"""Transfer progress: the counting reader must report every file byte exactly
once and otherwise behave like the underlying file, and the bar must no-op off a TTY."""
import os

import httpx

from orchard.client import _CountingReader
from orchard.output import transfer_progress


def test_counting_reader_counts_and_delegates(tmp_path):
    f = tmp_path / "blob.bin"
    f.write_bytes(b"x" * 5000)
    seen = []
    r = _CountingReader(f.open("rb"), seen.append)
    assert r.read(1000) == b"x" * 1000
    assert r.seek(0, os.SEEK_END) == 5000   # seek delegates to the real handle
    assert r.tell() == 5000                 # tell delegates too
    r.seek(0)
    r.read()
    r.close()
    assert sum(seen) == 1000 + 5000         # only read() bytes counted, seeks ignored


def test_multipart_streams_through_reader(tmp_path):
    f = tmp_path / "app.apk"
    data = os.urandom(123456)
    f.write_bytes(data)
    seen = []
    fh = _CountingReader(f.open("rb"), seen.append)
    req = httpx.Client().build_request(
        "POST", "http://x/install", files=[("file", ("app.apk", fh))])
    body = req.read()                       # forces httpx to stream the file out
    fh.close()
    assert sum(seen) == len(data)           # every file byte reported once, no double count
    assert len(body) >= len(data)


def test_transfer_progress_noop_without_tty():
    # pytest captures stderr, so err_console.is_terminal is False -> no-op callback.
    with transfer_progress("x", 10) as advance:
        advance(5)                          # must not raise
