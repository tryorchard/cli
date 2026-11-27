"""Interactive device shell over the /shell WebSocket.

The channel is text: keystrokes go up as text, terminal size as a JSON
`{"t":"resize",...}` message (the same contract the browser xterm uses). The
local terminal is put in raw mode and ALWAYS restored in a finally, so a dropped
connection or an exception never leaves the user's terminal wrecked.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import sys

from . import wsbridge
from .config import Config
from .output import fail


def interactive_shell(cfg: Config, uuid: str) -> None:
    _interactive("orchard shell", wsbridge.ws_url(cfg, uuid, "shell"))


def interactive_console(cfg: Config, uuid: str, process: str | None = None) -> None:
    """Interactive on-device lldb console over the /debugger/console channel."""
    params = {"process": process} if process else {}
    _interactive("orchard debugger console",
                 wsbridge.ws_url(cfg, uuid, "debugger/console", **params))


def interactive_raw(cfg: Config, url: str, label: str = "orchard remote shell") -> None:
    """Interactive shell over an arbitrary control-plane WS (e.g. a remote cloud
    sandbox at ws/remote/<pk>/shell). Raw bytes, no resize framing: the remote
    shell consumer writes every frame straight to the sandbox's stdin, so a
    resize JSON would land as literal keystrokes."""
    _interactive(label, url, resize=False)


def _interactive(label: str, url: str, resize: bool = True) -> None:
    try:
        import termios  # noqa: F401
        import tty       # noqa: F401
    except ImportError:
        raise fail(f"`{label}` needs a POSIX terminal")
    if not sys.stdin.isatty():
        raise fail(f"`{label}` needs an interactive terminal (stdin is not a tty)")
    try:
        asyncio.run(_run(url, resize=resize))
    except KeyboardInterrupt:
        pass


async def _run(url: str, resize: bool = True) -> None:
    import termios
    import tty

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    loop = asyncio.get_running_loop()

    async with wsbridge.connect(url) as ws:
        async def send_resize() -> None:
            if not resize:
                return
            cols, rows = shutil.get_terminal_size(fallback=(80, 24))
            try:
                await ws.send(json.dumps({"t": "resize", "cols": cols, "rows": rows}))
            except Exception:
                pass

        queue: asyncio.Queue = asyncio.Queue()

        def on_stdin() -> None:
            try:
                data = os.read(fd, 4096)
            except OSError:
                data = b""
            queue.put_nowait(data or None)      # None signals EOF (Ctrl-D closed stdin)

        async def sender() -> None:
            while True:
                data = await queue.get()
                if data is None:
                    break
                await ws.send(data.decode(errors="ignore"))

        async def receiver() -> None:
            async for msg in ws:
                sys.stdout.write(msg if isinstance(msg, str) else msg.decode(errors="ignore"))
                sys.stdout.flush()

        try:
            tty.setraw(fd)
            loop.add_reader(fd, on_stdin)
            if resize:
                loop.add_signal_handler(signal.SIGWINCH,
                                        lambda: asyncio.ensure_future(send_resize()))
            await send_resize()
            snd = asyncio.create_task(sender())
            rcv = asyncio.create_task(receiver())
            _, pending = await asyncio.wait({snd, rcv}, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
        finally:
            try:
                loop.remove_reader(fd)
            except Exception:
                pass
            if resize:
                try:
                    loop.remove_signal_handler(signal.SIGWINCH)
                except (NotImplementedError, ValueError):
                    pass
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)
            sys.stdout.write("\r\n")
            sys.stdout.flush()
