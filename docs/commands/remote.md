# remote: cloud sandboxes

`orchard remote` drives **cloud** sandboxes (e2b / daytona / modal), as opposed
to node-hosted devices. Remote sandboxes are addressed by their **record id** or
their **name** (not a uuid). Everything here is gated by the `platform.remote`
feature on your org.

## Credentials

A provider credential (an API key, per workspace) must be stored before you can
create sandboxes. For Modal the key is `token_id:token_secret`.

```bash
orchard remote cred add modal "tok_id:tok_secret" --label mine
orchard remote cred ls
orchard remote cred rm 3
```

## Lifecycle

```bash
orchard remote create modal box --image python:3.12-slim --cpu 2 --ttl 60
orchard remote ls
orchard remote get box
orchard remote stop box
orchard remote rm box
orchard remote sync                             # adopt sandboxes launched on the provider
```

`--ttl <minutes>` auto-terminates the sandbox; `--image`, `--cpu`, `--memory`
and `--region` are passed through to the provider (and counted against your
org's quota).

Every verb takes the sandbox's **name** (unique in the workspace) or its
**uuid**; the examples use names. `sync` adopts any sandbox launched straight on
Modal/Daytona/E2B so it shows up here, across every stored credential.

## Interact

```bash
orchard remote shell box                       # interactive shell
orchard remote push box ./data.json /root/data.json
orchard remote pull box /root/out.json -o ./out.json
orchard remote logs box                        # stream logs (Ctrl-C to stop)
orchard remote metrics box                     # cpu / mem / uptime
```

`logs` streams the sandbox's main-process output; a sandbox created with no
long-running entrypoint is usually quiet there, so run a command in `shell` to
see its output. `metrics` is sampled from inside the guest, since the providers
expose no first-class per-sandbox telemetry.
