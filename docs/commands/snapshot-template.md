# `orchard snapshot` & `orchard template`

## Snapshots

Point-in-time captures of a single device.

```bash
orchard snapshot list my-pixel          # a device's snapshots (omit the selector for the whole org)
orchard snapshot create  my-pixel clean
orchard snapshot restore my-pixel clean
orchard snapshot rm      my-pixel clean
```

## Templates

Reusable device images you launch fresh copies from.

```bash
orchard template list
orchard template save   my-pixel golden --visibility org --description "baseline"
orchard template launch <template-id> from-tpl
orchard template rm     <template-id>
```

`template save` captures the current device (optionally a named snapshot of it)
as a template; `template launch` creates a new sandbox from it.

### Launch a new sandbox from a snapshot

A template can embed a snapshot, so a sandbox launched from it **boots straight
into that snapshot's state**. The device must be stopped when the template is
saved (it is copied at rest):

```bash
orchard snapshot create my-pixel clean     # capture the state you want
orchard sandbox stop     my-pixel
orchard template save    my-pixel "Clean Pixel" --snapshot clean
orchard template launch  <template-id> fresh-pixel   # boots into 'clean'
```

## Portable AVD profiles (Android)

A template lives only on the node that made it. A **profile** is that same AVD as
one portable `.tar` anyone can import onto another node — the disk images plus a
manifest naming the Android **system image** it needs (the base image itself is
not bundled; the importer fetches it with `sdkmanager`, exactly as a fresh AVD
would). Export works on a **stopped** AVD (or a template).

```bash
# Export a stopped device's AVD to ./my-pixel.tar (or -o <path>)
orchard template export my-pixel -o my-pixel.tar

# Import a profile onto a node as a new, launchable template
orchard template import my-pixel.tar "Golden Pixel" --node mac-ios
orchard template import my-pixel.tar "Golden Pixel" --node mac-ios --install-image
```

`--install-image` downloads the base system image on the node if it is missing
(otherwise the import still succeeds and prints the `sdkmanager` line to run).

Profiles are multi-GB. `import` streams the file **directly from your machine to
the node** — the control plane only authorizes the upload and records the
resulting template, so nothing is buffered in the backend. Your machine must be
able to reach the node's agent (same LAN/VPN as the backend reaches it). Both
`export` and `import` show a live progress spinner while the node copies, signs
and registers the device.
