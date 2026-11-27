# `orchard file` & `orchard app`

## Files

```bash
orchard file ls   my-pixel /sdcard                 # list a directory
orchard file push my-pixel ./local.txt /data/local/tmp
orchard file pull my-pixel /sdcard/Download/x.pdf ./x.pdf
```

`pull` uses a short-lived signed grant under the hood, you just get the file.

## Apps

```bash
orchard app list my-pixel                          # add --user for third-party only
orchard app install my-pixel app.apk               # or several parts of a split APK / an .ipa
orchard app install my-pixel base.apk split_config.x86_64.apk
orchard app uninstall my-pixel com.example.app
```

`install` sends every file as one multipart upload, so split-APK sets install in
one call. On iOS sandboxes, pass an `.ipa`.
