# `orchard input`

Programmatic touch, swipe, type and key presses on a device. Every verb takes a
sandbox selector (uuid / uuid-prefix / name / tag) and drives the unified
control endpoint.

```bash
orchard input tap      my-pixel 540 1200          # tap at pixel (x, y)
orchard input swipe    my-pixel 540 1600 540 400 --ms 250   # drag (scroll)
orchard input key      my-pixel back              # home / back / recents / power / volup / voldown / enter …
orchard input text     my-pixel "hello@example.com"         # type into the focused field
orchard input tap-text my-pixel "Sign in"         # find an element by label and tap it
orchard input launch   my-pixel com.android.settings       # launch by package / bundle id
orchard input launch-intent my-pixel com.android.settings .Settings   # start an exported activity
orchard input launch-intent my-pixel com.example.app .DeepLink \
  --action android.intent.action.VIEW --data "myapp://open/42" --extra ref=home
```

`launch-intent` is Android only. The activity must be exported, or the device
refuses the launch. The component is a relative class (`.Settings`) or a full
class name. `--action` and `--data` set the intent; `--extra KEY=VALUE` repeats
for string extras.

Coordinates are device pixels. Take a screenshot first to pick them. Use the
Android screen (`orchard ui`), or read the display size from `orchard
sandbox get`.

`--ms` on `swipe` sets the drag duration (default 300). `--json` on any verb
prints the raw agent response instead of a status line. The device receives key
names as-is. A bad action or a missing parameter returns an error.
