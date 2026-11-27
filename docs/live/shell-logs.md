# `orchard shell` & `orchard logs`

## shell

```bash
orchard shell my-pixel
```

An interactive shell on the device. The CLI puts your terminal in raw mode, sends
a window-resize on `SIGWINCH`, and always restores the terminal on exit (even if
the connection drops). POSIX terminals only.

## logs

```bash
orchard logs my-pixel            # stream (follow); Ctrl-C to stop
orchard logs my-pixel --no-follow
```

Streams the device's log lines (logcat on Android, the system log on iOS).
