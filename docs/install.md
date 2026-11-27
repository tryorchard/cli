# Installation

The CLI is a Python package (Python ≥ 3.10) that installs an `orchard`
executable.

```bash
pipx install tryorchard-cli     # recommended, isolated, on your PATH
# or
pip install tryorchard-cli
```

From a checkout of this repository:

```bash
git clone https://github.com/tryorchard/cli
pip install -e cli
```

Verify:

```bash
orchard --help
```

## Optional external tools

Some live commands shell out to tools you already use; the CLI auto-detects them
and falls back to printing a local address if they're missing:

| Command | Needs | If absent |
|---|---|---|
| `orchard ui` (Android) | [`scrcpy`](https://github.com/Genymobile/scrcpy) + `adb` | prints the bridged `127.0.0.1:<port>` to run scrcpy yourself |
| `orchard ui` (iOS VM) | a VNC viewer (`vncviewer`/TigerVNC; macOS uses `open vnc://`) | prints `vnc://127.0.0.1:<port>` + password |
| `orchard adb` | `adb` (to connect to the bridged port) | still bridges; you run `adb connect` |

Nothing is required for the REST commands (sandbox/snapshot/key/team/…) or for
`shell`, `logs`, `file` and `app`.

## Shell completion

Tab-completion for commands, sub-commands and options:

```bash
orchard --install-completion        # installs for your shell (bash/zsh/fish)
# then restart the shell, or source the file it names
orchard --show-completion           # just print the script (to inspect/pipe)
```

## Back-compat

The older standalone scripts remain available as `orchard-adb` and
`orchard-tunnel`; they are thin aliases for `orchard adb` / `orchard tunnel`.

Next: [Authentication](auth.md).
