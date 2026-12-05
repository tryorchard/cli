"""The one place that knows Orchard's REST wire: base URL, auth header, and
how a server error turns into a message a human can act on."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import httpx

from .config import Config

# A progress sink: called with the number of bytes transferred since the last call.
Progress = Callable[[int], None]


class _CountingReader:
    """Wraps a binary file object so every `.read()` reports the bytes consumed to a
    progress callback. Everything else (seek/tell/close/fileno) delegates, so httpx
    can still size a multipart part and stream it from disk without buffering it."""

    def __init__(self, fh, progress: "Progress | None"):
        self._fh = fh
        self._progress = progress

    def read(self, size: int = -1) -> bytes:
        data = self._fh.read(size)
        if data and self._progress:
            self._progress(len(data))
        return data

    def __getattr__(self, name):
        return getattr(self._fh, name)


class ApiError(Exception):
    """A non-2xx REST response, with a message mapped for the terminal."""

    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(self.user_message)

    @property
    def user_message(self) -> str:
        if self.status == 401:
            return "the API key is invalid or expired (check ORCHARD_API_KEY)"
        if self.status == 404:
            return self.detail or "no such sandbox, or this key may not reach it"
        return self.detail or f"request failed ({self.status})"


def _detail(r: httpx.Response) -> str:
    try:
        body = r.json()
    except Exception:
        return r.text[:300].strip()
    if isinstance(body, dict):
        return str(body.get("detail") or body)
    return str(body)


class Client:
    """Thin httpx wrapper. Transport only — commands own presentation."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        headers = {"Authorization": f"Bearer {cfg.token}"}
        if cfg.org:
            headers["X-Orchard-Org"] = cfg.org
        if cfg.ws:
            headers["X-Orchard-Workspace"] = cfg.ws
        self._c = httpx.Client(base_url=cfg.api_base, headers=headers, timeout=60.0)

    # -- lifecycle --------------------------------------------------------
    def close(self) -> None:
        self._c.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- verbs ------------------------------------------------------------
    def _request(self, method: str, path: str, **kw):
        r = self._c.request(method, path, **kw)
        if r.status_code >= 400:
            raise ApiError(r.status_code, _detail(r))
        if r.status_code == 204 or not r.content:
            return None
        return r.json()

    def get(self, path: str, **kw):
        return self._request("GET", path, **kw)

    def get_content(self, path: str, **kw) -> bytes:
        """A GET whose body is raw bytes (e.g. a screenshot), not JSON."""
        r = self._c.request("GET", path, **kw)
        if r.status_code >= 400:
            raise ApiError(r.status_code, _detail(r))
        return r.content

    def post(self, path: str, json=None, **kw):
        return self._request("POST", path, json=json, **kw)

    def patch(self, path: str, json=None, **kw):
        return self._request("PATCH", path, json=json, **kw)

    def delete(self, path: str, **kw):
        return self._request("DELETE", path, **kw)

    def post_files(self, path: str, files: list[tuple[str, Path]], data: dict | None = None,
                   timeout: float | None = None, progress: "Progress | None" = None):
        """multipart POST (APK install, file upload). `files` is [(field, path)].
        `timeout` overrides the default for large uploads (an AVD profile is GBs).
        `progress` is called with bytes read as the files stream out."""
        handles = [(field, (p.name, _CountingReader(p.open("rb"), progress))) for field, p in files]
        kw = {"files": handles, "data": data or {}}
        if timeout is not None:
            kw["timeout"] = timeout
        try:
            return self._request("POST", path, **kw)
        finally:
            for _, (_, fh) in handles:
                fh.close()

    def post_stream(self, path: str, source: Path, params: dict | None = None,
                    timeout: float = 7200.0, progress: "Progress | None" = None):
        """POST a file as a raw streaming body (no multipart) — for a multi-GB upload
        that must not be buffered. Reads the file in chunks via a generator so neither
        the client nor the server ever holds the whole file. Metadata rides the query."""
        size = source.stat().st_size

        def chunks():
            with source.open("rb") as fh:
                while data := fh.read(1 << 20):
                    if progress:
                        progress(len(data))
                    yield data

        return self._request("POST", path, params=params or {}, content=chunks(),
                             headers={"Content-Type": "application/octet-stream",
                                      "Content-Length": str(size)},
                             timeout=timeout)

    def stream_file_to(self, base_url: str, path: str, token: str, source: Path,
                       timeout: float = 7200.0, progress: "Progress | None" = None):
        """Stream a file as a raw body straight to a node agent (not the control plane),
        chunked so nothing is buffered. Used for direct multi-GB AVD uploads."""
        size = source.stat().st_size

        def chunks():
            with source.open("rb") as fh:
                while data := fh.read(1 << 20):
                    if progress:
                        progress(len(data))
                    yield data

        with httpx.Client(timeout=httpx.Timeout(timeout, connect=10)) as c:
            r = c.post(f"{base_url.rstrip('/')}{path}", content=chunks(),
                       headers={"Authorization": f"Bearer {token}",
                                "Content-Type": "application/octet-stream",
                                "Content-Length": str(size)})
            if r.status_code >= 400:
                raise ApiError(r.status_code, _detail(r))
            return r.json()

    def stream_to_file(self, path: str, dest: Path, timeout: float = 3600.0,
                       progress: "Progress | None" = None) -> int:
        """Stream an authed endpoint (relative path) to a file — for large downloads
        like an AVD profile. Carries the normal Authorization header."""
        total = 0
        with self._c.stream("GET", path, timeout=timeout) as r:
            if r.status_code >= 400:
                r.read()
                raise ApiError(r.status_code, _detail(r))
            with dest.open("wb") as fh:
                for chunk in r.iter_bytes(1 << 20):
                    fh.write(chunk)
                    total += len(chunk)
                    if progress:
                        progress(len(chunk))
        return total

    def download(self, absolute_url: str, dest: Path, progress: "Progress | None" = None) -> int:
        """Stream a signed-grant URL (full URL incl. ?token=) to a file. The
        grant is the credential, so this call carries no Authorization header."""
        total = 0
        with httpx.Client(timeout=300.0) as raw, \
                raw.stream("GET", absolute_url) as r:
            if r.status_code >= 400:
                raise ApiError(r.status_code, _detail(r))
            with dest.open("wb") as fh:
                for chunk in r.iter_bytes(65536):
                    fh.write(chunk)
                    total += len(chunk)
                    if progress:
                        progress(len(chunk))
        return total
