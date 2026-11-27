# Orchard CLI

Drive Orchard iOS and Android device sandboxes from your terminal — launch and
manage devices, stream the screen, run `adb`/`scrcpy`/`vnc`/shell, tail logs,
push/pull files, instrument with Frida, and attach the on-device debugger.

## Install

```sh
pip install tryorchard-cli
```

This installs the `orchard` command (plus `orchard-adb` and `orchard-tunnel`).

## Quickstart

```sh
orchard key set <your-api-key>          # authenticate to your control plane
orchard sandbox launch --platform android
orchard sandbox list
orchard sandbox shell <device>          # interactive shell
orchard debugger attach <device> --process <package>   # on-device lldb
orchard frida ...                       # instrument an app
```

Command groups: `sandbox`, `tag`, `snapshot`, `template`, `kernel`, `input`,
`telephony`, `relay`, `frida`, `record`, `debugger`, `key`, `team`, `member`.
Run `orchard --help` (or `orchard <group> --help`) for the full set.

## Links

- Orchard: https://tryorchard.com
