# Command reference

_Generated from the CLI itself (`python docs/gen_reference.py`); every command, argument and option below is exactly what the tool accepts._

## Global options

Passed to any command, or set once as environment variables:

| Flag | Env var | Meaning |
|---|---|---|
| `--url` | `ORCHARD_API_URL` (`ORCHARD_URL` legacy) | Control-plane URL (defaults to `https://app.tryorchard.dev`) |
| `--token` | `ORCHARD_API_KEY` | API key (or a JWT) |
| `--org` | `ORCHARD_ORG` | Organization slug |
| `--ws` | `ORCHARD_WS` | Workspace slug |
| `--json` | — | Machine-readable JSON output |

## Commands

### `adb`

Android: bridge the device's adb transport to a local TCP port.

**Arguments**

- `selector`  — required

**Options**

- `--listen` `<TEXT>`  — default `127.0.0.1:5555`
  local host:port

### `app`

Apps on the device (install/list/uninstall).

Subcommands: `install`, `list`, `uninstall`

#### `app install`

**Arguments**

- `selector`  — required
- `apk`  — required
  One .apk, or several split APKs.

#### `app list`

**Arguments**

- `selector`  — required

**Options**

- `--user`
  Only third-party apps.

#### `app uninstall`

**Arguments**

- `selector`  — required
- `package`  — required

### `cert`

Install/list/remove a custom CA in the device's system trust store.

**Arguments**

- `selector`  — required

**Options**

- `--add` `<TEXT>`
  install this PEM CA file (your Burp/Caido/HTTPToolkit/mitmproxy root)
- `--remove` `<TEXT>`
  remove a CA by its hash

### `connect`

Forward the device's debug transport (adb) to a local port.

**Arguments**

- `selector`  — required

**Options**

- `--listen` `<TEXT>`  — default `127.0.0.1:5555`
  local host:port

### `debugger`

On-device lldb debugger (lldb-server + attach).

Subcommands: `console`, `gdb`, `gdb-stop`, `install`, `start`, `status`

#### `debugger console`

Open an interactive lldb console attached to the device (Ctrl-D to exit).

**Arguments**

- `selector`  — required

**Options**

- `--process`, `-p` `<TEXT>`
  Process to attach the console to.

#### `debugger gdb`

Attach a gdbserver to an app for gdb/pwndbg (needs a rooted device + the app
running). Then open the tunnel with `orchard gdb <selector>` and `target remote` it.

**Arguments**

- `selector`  — required

**Options**

- `--process`, `-p` `<TEXT>`  — required
  Running app process (package) to attach gdb to.

#### `debugger gdb-stop`

Detach gdb — stop the on-device gdbserver (the app resumes).

**Arguments**

- `selector`  — required

#### `debugger install`

Push lldb-server to the device (needs root) and start it.

**Arguments**

- `selector`  — required

#### `debugger start`

Start lldb-server, optionally attached to a process.

**Arguments**

- `selector`  — required

**Options**

- `--process`, `-p` `<TEXT>`
  Process to attach to on start.

#### `debugger status`

Report lldb-server state on the device.

**Arguments**

- `selector`  — required

### `file`

Files on the device (ls/push/pull).

Subcommands: `ls`, `pull`, `push`

#### `file ls`

**Arguments**

- `selector`  — required
- `path`
  Directory on the device.

#### `file pull`

Download a device file (via a short-lived signed grant).

**Arguments**

- `selector`  — required
- `remote`  — required

**Options**

- `--out`, `-o` `<TEXT>`
  Local destination.

#### `file push`

Upload a local file into a device directory.

**Arguments**

- `selector`  — required
- `local`  — required
- `dest`  — required
  Destination directory on the device.

### `forward`

Port-forward a local port to a device port (or -r to expose a local port to the device).

**Arguments**

- `selector`  — required
- `spec`  — required
  forward <local>:<device>; with -r (reverse) <device>:<local>

**Options**

- `-r`, `--reverse`
  reverse: expose your local port to the device (device:local)

### `frida`

Manage frida-server and run frida scripts on a device.

Subcommands: `inject`, `install`, `start`, `status`, `stop`, `stream`, `verify`

#### `frida inject`

Run a frida script against a process, then print its output. Android only.

**Arguments**

- `selector`  — required
- `script`  — required
  Path to a .js script, or '-' for stdin.

**Options**

- `--process`, `-p` `<TEXT>`  — required
  Target process (an app package or label).
- `--timeout`, `-t` `<TEXT>`  — default `6.0`
  Seconds to run the script (1-30).

#### `frida install`

Install frida-server and start it (slow: it pulls packages).

**Arguments**

- `selector`  — required

#### `frida start`

Start frida-server.

**Arguments**

- `selector`  — required

#### `frida status`

Report frida-server state on the device.

**Arguments**

- `selector`  — required

#### `frida stop`

Stop frida-server.

**Arguments**

- `selector`  — required

#### `frida stream`

Run a frida script and stream its output live, until Ctrl-C. Android only.

**Arguments**

- `selector`  — required
- `script`  — required
  Path to a .js script, or '-' for stdin.

**Options**

- `--process`, `-p` `<TEXT>`  — required
  Target process (an app package or label).
- `--timeout`, `-t` `<TEXT>`
  Seconds to run (0 = until Ctrl-C).

#### `frida verify`

Prove frida works by attaching and tracing a process.

**Arguments**

- `selector`  — required

**Options**

- `--process`, `-p` `<TEXT>`
  Process to attach to (default: a busy one).

### `gdb`

Bridge a debug sandbox's guest-kernel gdb stub to a local port.

**Arguments**

- `selector`  — required

**Options**

- `--listen` `<TEXT>`  — default `127.0.0.1:1234`
  local host:port

### `idb`

iOS: bridge the device's SSH/debug transport to a local TCP port.

**Arguments**

- `selector`  — required

**Options**

- `--listen` `<TEXT>`  — default `127.0.0.1:22222`
  local host:port

### `input`

Touch, swipe, type and press keys on a device.

Subcommands: `key`, `launch`, `launch-intent`, `swipe`, `tap`, `tap-text`, `text`

#### `input key`

Press a key: home, back, recents, power, volup, voldown, enter, …

**Arguments**

- `selector`  — required
- `name`  — required

#### `input launch`

Launch an app by package id (Android) / bundle id (iOS).

**Arguments**

- `selector`  — required
- `package`  — required

#### `input launch-intent`

Start an exported activity COMPONENT in PACKAGE (Android only).

COMPONENT may be a relative class (.MainActivity) or a full class name. The
activity must be exported, or the device refuses the launch.

**Arguments**

- `selector`  — required
- `package`  — required
- `component`  — required

**Options**

- `--action`, `-a` `<TEXT>`
  Intent action.
- `--data`, `-d` `<TEXT>`
  Intent data URI.
- `--extra`, `-e` `<TEXT>`
  String extra KEY=VALUE (repeatable).

#### `input swipe`

Swipe/drag from X1 Y1 to X2 Y2.

**Arguments**

- `selector`  — required
- `x1`  — required
- `y1`  — required
- `x2`  — required
- `y2`  — required

**Options**

- `--ms` `<TEXT>`  — default `300`
  Duration in milliseconds.

#### `input tap`

Tap (click) at pixel coordinates X Y.

**Arguments**

- `selector`  — required
- `x`  — required
- `y`  — required

#### `input tap-text`

Find an on-screen element whose label matches TEXT and tap it.

**Arguments**

- `selector`  — required
- `text`  — required

#### `input text`

Type TEXT into the focused field.

**Arguments**

- `selector`  — required
- `text`  — required

### `kernel`

Node kernel store, live kernel params, and the kernel option catalog.

Subcommands: `catalog`, `download`, `list`, `set-params`, `upload`

#### `kernel catalog`

Show the modular-kernel option catalog (every create/live kernel toggle).

**Options**

- `--platform` `<TEXT>`  — default `android`
  android | ios

#### `kernel download`

Download a node kernel / vmlinux file (e.g. for local gdb symbols).

**Arguments**

- `node`  — required
  node name
- `name`  — required
  kernel file name in the node's store

**Options**

- `--out`, `-o` `<TEXT>`
  local destination (default: ./<name>)

#### `kernel list`

List a node's kernel store (kernel / ramdisk / vmlinux files).

**Arguments**

- `node`  — required
  node name

#### `kernel set-params`

Set a sandbox's extra guest-kernel command-line params. Reboot to apply.

**Arguments**

- `selector`  — required
  sandbox uuid / name / tag
- `params`  — required
  extra guest-kernel command line (applied on next boot)

#### `kernel upload`

Upload a kernel file into a node's store (usable as --kernel/--ramdisk at create).

**Arguments**

- `node`  — required
  node name
- `path`  — required
  local kernel / ramdisk / vmlinux file (admin only)

### `key`

API keys, including fine-grained scoped keys.

Subcommands: `add`, `list`, `revoke`

#### `key add`

Mint an API key. Prints the secret once — store it now.

**Arguments**

- `name`  — required

**Options**

- `--sandbox` `<TEXT>`
  Limit the key to this sandbox (uuid/name/tag). Repeatable.
- `--tag` `<TEXT>`
  Limit the key to all sandboxes carrying this tag (incl. future).
- `--cap` `<TEXT>`
  Allow only these capabilities (feature keys). Repeatable.
- `--expires` `<TEXT>`
  Days until the key expires.

#### `key list`

#### `key revoke`

**Arguments**

- `key_id`  — required

### `logs`

Stream a sandbox's logs.

**Arguments**

- `selector`  — required

**Options**

- `--follow`, `-f`, `--no-follow`  — default `True`
  Keep streaming (Ctrl-C to stop).

### `member`

Org members and invites.

Subcommands: `invite`, `list`, `rm`, `role`

#### `member invite`

Create an org invite token.

**Options**

- `--role` `<TEXT>`  — default `member`
  member | admin

#### `member list`

#### `member rm`

**Arguments**

- `member_id`  — required

**Options**

- `--yes`, `-y`

#### `member role`

**Arguments**

- `member_id`  — required
- `role`  — required

### `proxy`

Show, set, or clear the device's HTTP(S) proxy.

**Arguments**

- `selector`  — required

**Options**

- `--set` `<TEXT>`
  point the device proxy at host:port (e.g. 10.0.2.2:8080)
- `--clear`
  remove the device proxy

### `record`

Record, list, replay and download device action recordings.

Subcommands: `actions`, `download`, `list`, `replay`, `rm`, `start`, `stop`

#### `record actions`

Print a recording's action log.

**Arguments**

- `selector`  — required
- `rid`  — required

#### `record download`

Download a recording's mp4 video.

**Arguments**

- `selector`  — required
- `rid`  — required

**Options**

- `--out`, `-o` `<TEXT>`
  Output file (default <rid>.mp4).

#### `record list`

List a device's recordings.

**Arguments**

- `selector`  — required

#### `record replay`

Replay a recording's actions on the device.

**Arguments**

- `selector`  — required
- `rid`  — required

**Options**

- `--speed` `<TEXT>`  — default `1.0`
  Replay speed multiplier.

#### `record rm`

Delete a recording.

**Arguments**

- `selector`  — required
- `rid`  — required

#### `record start`

Start recording actions on a device.

**Arguments**

- `selector`  — required

#### `record stop`

Stop the active recording and show its meta.

**Arguments**

- `selector`  — required

### `relay`

Physical device relays: list connected phones and test attestation/integrity relaying.

Subcommands: `devices`, `enroll-token`, `test`

#### `relay devices`

List physical device-relay nodes with live connection + capability status.

#### `relay enroll-token`

Mint a single-use token to enrol a phone into your org (install the app, paste it).

**Options**

- `--name` `<TEXT>`  — default ``
  optional label for the token

#### `relay test`

Force a relay round-trip to a connected device and report if it relays properly.

**Arguments**

- `device`  — required
  device relay node name or id

### `remote`

Remote (cloud) sandboxes: e2b / daytona / modal.

Subcommands: `create`, `cred`, `get`, `logs`, `ls`, `metrics`, `pull`, `push`, `rm`, `shell`, `start`, `stop`, `sync`

#### `remote create`

Create a remote sandbox (a provider credential must be stored first).

**Arguments**

- `provider`  — required
- `name`  — required

**Options**

- `--image` `<TEXT>`  — default ``
  Image (registry tag, provider-specific).
- `--cpu` `<TEXT>`
  vCPUs (quota-checked).
- `--memory` `<TEXT>`
  Memory in MB (quota-checked).
- `--region` `<TEXT>`  — default ``
- `--ttl` `<TEXT>`
  Auto-terminate after N minutes (0 = none).

#### `remote cred`

Provider credentials (API keys).

Subcommands: `add`, `ls`, `rm`

##### `remote cred add`

Store (and verify) a provider API key for this workspace.

**Arguments**

- `provider`  — required
- `key`  — required

**Options**

- `--label` `<TEXT>`  — default ``
- `--config` `<TEXT>`  — default ``
  Non-secret settings as JSON.

##### `remote cred ls`

##### `remote cred rm`

**Arguments**

- `pk`  — required

#### `remote get`

Show one remote sandbox.

**Arguments**

- `ref`  — required

#### `remote logs`

Stream a remote sandbox's logs (Ctrl-C to stop).

**Arguments**

- `ref`  — required

#### `remote ls`

List this workspace's remote sandboxes.

#### `remote metrics`

A live resource sample (cpu/mem/uptime, sampled inside the sandbox).

**Arguments**

- `ref`  — required

#### `remote pull`

Download a file out of a remote sandbox.

**Arguments**

- `ref`  — required
- `path`  — required

**Options**

- `--out`, `-o` `<TEXT>`
  Local destination.

#### `remote push`

Upload a local file into a remote sandbox.

**Arguments**

- `ref`  — required
- `local`  — required
- `dest`
  Destination path in the sandbox.

#### `remote rm`

Terminate a remote sandbox.

**Arguments**

- `ref`  — required

#### `remote shell`

Interactive shell in a remote sandbox.

**Arguments**

- `ref`  — required

#### `remote start`

**Arguments**

- `ref`  — required

#### `remote stop`

**Arguments**

- `ref`  — required

#### `remote sync`

Adopt sandboxes launched directly on the provider (Modal/Daytona/E2B) so
they show up and are manageable here, across every stored credential.

### `sandbox`

List, create, edit and control sandboxes.

Subcommands: `create`, `edit`, `get`, `list`, `rm`, `start`, `stop`

#### `sandbox create`

Create a sandbox (iOS vm or Android avd).

**Arguments**

- `name`  — required

**Options**

- `--platform` `<TEXT>`  — default `android`
  ios | android
- `--cpu` `<TEXT>`  — default `2`
- `--memory` `<TEXT>`  — default `2048`
  MiB
- `--image` `<TEXT>`
  Android system image / iOS preset
- `--node` `<TEXT>`
- `--rooted`
  root the device (adb root on a userdebug image; user builds need --kernel/--ramdisk)
- `--kernel-gdb`
  boot with the guest-kernel gdb stub (halts on connect); bridge it with `orchard gdb` (Android/iOS)
- `--kernel` `<TEXT>`
  custom guest kernel Image filename in the node's kernels dir (Android)
- `--ramdisk` `<TEXT>`
  custom ramdisk filename in the kernels dir (Android)
- `--kernel-cmdline` `<TEXT>`
  raw extra kernel command line — expert (Android)
- `--prop` `<TEXT>`
  boot prop key=value, repeatable (Android)
- `--device-profile` `<TEXT>`
  named identity preset, e.g. 'orchard-pixel-7' (Android)
- `--isolated`
  max isolation: run the emulator in a locked-down namespace with NO network egress (Android)
- `--wait`
  (reserved) poll until running

#### `sandbox edit`

Change notes, size, or tag/color.

**Arguments**

- `selector`  — required

**Options**

- `--notes` `<TEXT>`
- `--cpu` `<TEXT>`
- `--memory` `<TEXT>`
  MiB (sandbox must be stopped)
- `--tag` `<TEXT>`
- `--tag-color` `<TEXT>`
  #rrggbb

#### `sandbox get`

Show one sandbox.

**Arguments**

- `selector`  — required
  uuid / name / tag

#### `sandbox list`

List your running sandboxes (name, uuid, platform, state, tag, region).

**Options**

- `--all`, `-a`
  Show stopped/unknown devices too (default: running only).

#### `sandbox rm`

Terminate a sandbox (deletes its disk).

**Arguments**

- `selector`  — required

**Options**

- `--yes`, `-y`
  Skip the confirmation.

#### `sandbox start`

Start a sandbox.

**Arguments**

- `selector`  — required

#### `sandbox stop`

Stop a sandbox.

**Arguments**

- `selector`  — required

### `screen`

Open the device's live screen, auto-picking the viewer for the platform
(scrcpy for Android, VNC for an iOS VM, a browser player otherwise).

**Arguments**

- `selector`  — required

**Options**

- `--webrtc`
  Force the browser/WebRTC player.

### `screenshot`

Save a one-shot screenshot of any sandbox.

**Arguments**

- `selector`  — required

**Options**

- `-o`, `--output` `<TEXT>`
  Write the PNG/JPEG here (default: a temp file).

### `shell`

Interactive shell on the device.

**Arguments**

- `selector`  — required

### `snapshot`

Point-in-time sandbox snapshots.

Subcommands: `create`, `list`, `restore`, `rm`

#### `snapshot create`

**Arguments**

- `selector`  — required
- `name`  — required

#### `snapshot list`

**Arguments**

- `selector`
  Limit to one sandbox (else whole org).

#### `snapshot restore`

**Arguments**

- `selector`  — required
- `name`  — required

#### `snapshot rm`

**Arguments**

- `selector`  — required
- `name`  — required

### `tag`

Set a sandbox's tag and color.

Subcommands: `set`

#### `tag set`

Set a sandbox's tag (and optionally its chip color).

**Arguments**

- `selector`  — required
- `tag`  — required

**Options**

- `--color` `<TEXT>`
  #rrggbb

### `team`

Workspaces (teams) in your org.

Subcommands: `create`, `list`, `rm`

#### `team create`

**Arguments**

- `name`  — required

#### `team list`

#### `team rm`

**Arguments**

- `slug`  — required

**Options**

- `--yes`, `-y`

### `telephony`

Inject inbound SMS / GSM calls into a device.

Subcommands: `call`, `sms`

#### `telephony call`

Drive a GSM voice call (Android): call|accept|busy|cancel|hold [NUMBER].

**Arguments**

- `selector`  — required
- `action`  — required

**Options**

- `--number` `<TEXT>`  — default ``

#### `telephony sms`

Deliver an inbound SMS: NUMBER TEXT, or a raw --pdu <hex>.

**Arguments**

- `selector`  — required

**Options**

- `--number` `<TEXT>`  — default ``
- `--text` `<TEXT>`  — default ``
- `--pdu` `<TEXT>`  — default ``
  raw SMS PDU as even-length hex (binary/flash/MMS)

### `template`

Reusable sandbox templates.

Subcommands: `export`, `import`, `launch`, `list`, `rm`, `save`

#### `template export`

Export a stopped sandbox's AVD as a portable profile (.tar) others can import.

**Arguments**

- `selector`  — required

**Options**

- `--output`, `-o` `<TEXT>`
  Where to write the .tar (default: ./<name>.tar).

#### `template import`

Import an AVD profile (.tar) onto a node as a reusable template.

The .tar is streamed DIRECTLY from here to the node (the control plane only
authorizes and records it), so a multi-GB profile never passes through the backend.

**Arguments**

- `file`  — required
  The .tar profile to import.
- `name`  — required
  A name for the template.

**Options**

- `--node` `<TEXT>`  — required
  Node to import the template onto.
- `--provider` `<TEXT>`  — default `android`
- `--install-image`
  Download the base system image if missing.

#### `template launch`

**Arguments**

- `template_id`  — required
- `name`  — required

#### `template list`

#### `template rm`

**Arguments**

- `template_id`  — required

#### `template save`

Save a sandbox as a template — optionally embedding a snapshot to boot from.

To launch a new sandbox from a snapshot: ``snapshot create`` it, ``sandbox stop``
the device, ``template save <device> <name> --snapshot <snap>``, then
``template launch <id> <new-name>``.

**Arguments**

- `selector`  — required
- `name`  — required

**Options**

- `--visibility` `<TEXT>`  — default `private`
  private | org
- `--description` `<TEXT>`  — default ``
- `--snapshot` `<TEXT>`
  Capture a named snapshot in the template, so a sandbox launched from it resumes that snapshot (the device must be stopped first).

### `tunnel`

Reverse-tunnel a local proxy into the guest.

**Arguments**

- `selector`  — required

**Options**

- `--to` `<TEXT>`
  forward every guest connection to this one local proxy (e.g. 127.0.0.1:8080, a Burp). Omit for a full tunnel: the device reaches anything your machine can.

### `ui`

Open the device's live screen (auto-picked for the platform).

**Arguments**

- `selector`  — required

**Options**

- `--webrtc`
  Force the browser/WebRTC player.
