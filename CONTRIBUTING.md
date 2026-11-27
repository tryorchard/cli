# Contributing to the Orchard CLI

`orchard` is a Typer CLI over the control-plane API. It has its own thin HTTP and
WebSocket clients (`client.py`, `wsbridge.py`) so it can ship independently of
the SDK.

## Layout

```
orchard/
  cli.py           root app + global options + error-to-message wrapper
  context.py       per-invocation client + config
  client.py        REST client        wsbridge.py   local<->WS bridges
  selector.py      selector resolution output.py     tables / JSON / status
  cmd_sandbox.py  cmd_input.py  cmd_frida.py  cmd_lifecycle.py
  cmd_access.py   cmd_net.py    cmd_exec.py   viewers.py  ptyshell.py
```

## Develop

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m pytest           # Typer CliRunner + a fake client; no live plane
orchard --help
```

## Conventions

- One command group per file (`cmd_<area>.py`), mounted in `cli.py`.
- A command resolves a selector, calls the API, then renders: human tables by
  default, raw JSON under `--json`. Use the `output.py` helpers; never print API
  errors as tracebacks (the root wrapper turns `ApiError`/`SelectorError` into a
  one-line message).
- Every new command gets a routing test (fake client) asserting the method, path
  and body. Keep `pytest` green.
