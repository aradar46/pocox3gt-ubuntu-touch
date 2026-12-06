# oFono fixes (installed on the phone by hand, 2026-11-29)

## ofonod: 0017 use-after-free in open_channel_cb (fixes the oFono startup crash)
- Base: sailfishos/ofono tag `1.29+git12` + UBports 24.04-1.x debian/patches (same as the phone's package).
- Patch: UBports 24.04-2.x commit a6763720 (upstream sailfish 434612cc), file in this folder.
- Built in the Libertine container (`~/Documents/ofono-sailfish`), configure flags from debian/rules.
- Installed: `/usr/sbin/ofonod` (original kept as `/usr/sbin/ofonod.orig-git12`).
- Result: 10/10 ofono starts, 0 crashes (before: 29 crashes in 30 starts with a SIM inserted).
- Undo: `sudo sh ~/chopin-ofono/undo.sh` (also undoes the binder plugin and the IMS deviceinfo line).
- Drop this when the phone moves to UT 24.04-2.x (it ships the patch).

## binderplugin.so: logical channel double unref (../ofono-binder-plugin/)
- Base: mer-hybris ofono-binder-plugin `1.1.25` + UBports 24.04-1.x patches. Patch = upstream bffd545.
- Installed: `/usr/lib/aarch64-linux-gnu/ofono-sailfish/plugins/binderplugin.so` (original `.orig-1.1.25`).
- Did not change the crash rate on its own; kept because it is a real upstream fix in the same SIM code.
