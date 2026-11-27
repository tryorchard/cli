# `orchard debugger`

Drive the on-device lldb debugger: push `lldb-server` to the device, start it,
and attach an interactive console to a process. Every verb takes a sandbox
selector (uuid / uuid-prefix / name / tag). These commands use the `shell`
capability (full ptrace access), so they need a rootable image. On Cuttlefish,
launch a debug sandbox (the `cuttlefish-debug` image).

## Check and control lldb-server

```bash
orchard debugger status  my-debug        # installed / running / port
orchard debugger install my-debug        # push lldb-server (needs root) and start it
orchard debugger start   my-debug
orchard debugger start   my-debug --process com.example.app
```

`status` reports whether `lldb-server` is installed, whether it is running, and
its port. `install` pushes the NDK `lldb-server` to the device and starts it.
`start` can attach to a process on start with `--process`.

## Interactive console

`console` opens an interactive lldb session attached to the device. Set
breakpoints, step, and read memory and registers as usual. Ctrl-D exits.

```bash
orchard debugger console my-debug --process com.example.app
```

The console needs an interactive terminal. For the whole userland-to-kernel
flow (frida, lldb, syscalls, kernel gdb) see
[Debugging a device, userland to kernel](../../DEBUGGING.md).

Add `--json` to `status`, `install` or `start` for the raw agent response.
