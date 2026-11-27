# `orchard adb` & `orchard tunnel`

These bridge a device channel to a local TCP port on your machine.

## adb

```bash
orchard adb my-pixel                     # defaults to 127.0.0.1:5555
orchard adb my-pixel --listen 127.0.0.1:5999
```

It prints the local address and holds the bridge open. In another terminal:

```bash
adb connect 127.0.0.1:5555
adb -s 127.0.0.1:5555 shell getprop ro.product.model
```

Everything adb can do (install, logcat, shell, `scrcpy -s …`) then works against
the remote device. Ctrl-C stops the bridge.

## idb

The iOS counterpart: bridge the iOS guest's SSH / debug transport to a local
port, so `ssh` / `scp` / `idb` reach the device.

```bash
orchard idb my-iphone                    # defaults to 127.0.0.1:22222
orchard idb my-iphone --listen 127.0.0.1:2222
```

```bash
ssh -p 22222 root@127.0.0.1
```

## forward

A direct, arbitrary-port forward in **either** direction.

```bash
# local -> device: reach a service the app listens on inside the device
orchard forward my-pixel 7777:7777
#   now 127.0.0.1:7777 on your machine hits the device's 127.0.0.1:7777

# device -> local (reverse, -r): expose a service on YOUR machine to the device
orchard forward -r my-pixel 8888:9000
#   now the device's 127.0.0.1:8888 reaches your 127.0.0.1:9000 (Android, via adb reverse)
```

The spec is always `<port>:<port>`: `<local>:<device>` for a forward, and
`<device>:<local>` with `-r` for the reverse. Works for any port — a debug
server, an HTTP backend, a gdbserver — not just the fixed adb/vnc channels. The
CLI holds the listener open until Ctrl-C.

## tunnel

A full reverse proxy tunnel: expose a proxy running on **your** machine (Burp,
mitmproxy, …) to the device, so the guest's *proxy* traffic flows through it.
(For a single raw port the other way, prefer `forward -r` above.)

```bash
orchard tunnel my-pixel --to 127.0.0.1:8080
```

The CLI holds the control channel open and opens a data stream per guest
connection; it reports when the guest proxy is pointed at your tool.

## gdb (guest kernel)

A sandbox with a guest-kernel gdb stub — a Cuttlefish **kernel-debug** sandbox
(the `cuttlefish-debug-kernel` image) or any running **iOS VM** (capability
`kernel-debug`) — can be bridged to a local port, the same way `orchard adb`
bridges adb:

```bash
orchard gdb my-debug --listen 127.0.0.1:1234
```

It prints the local address and holds the bridge open. In another terminal,
attach an aarch64-capable gdb (add `vmlinux`/a kernelcache for symbols):

```bash
gdb-multiarch -ex 'target remote 127.0.0.1:1234'
```

A kernel breakpoint freezes the whole VM, userland included. On Cuttlefish this
needs the `cuttlefish-debug-kernel` image (the stub halts the guest at boot until
gdb attaches); on iOS the stub is enabled live on any running VM, and the browser
**Kernel gdb** panel gives the same session. For the full recipe and the
`vmlinux` download, see [Debugging a device, userland to kernel](../../DEBUGGING.md).
