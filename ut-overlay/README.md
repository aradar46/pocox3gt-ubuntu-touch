Files laid over the Ubuntu Touch rootfs when building build/ut/rootfs.img (scripts/make-ut-images.py).
`system/` maps to `/` in the image, same as `overlay/system/` in UBports community ports.
`debug/` also maps to `/`, but only with `make-ut-images.py --debug`: the early USB root telnet shell
(no password). Never use a debug build for real use.
The ssh public key for phablet is added by the script from tools/ssh/chopin_ed25519.pub (not stored here).

Chopin hardware settings:
- `90-chopin-hwc2.conf` forces Mir's HWC2 path to avoid a competing legacy display driver.
- `90-chopin-wifi.rules` lets the network indicator control the MTK radio as group radio.
- `90-chopin-wifi.conf` excludes wlan1/ap0 so Settings uses wlan0.
- `device-hacks` enables station mode after vendor calibration is ready, through the existing
  device-hacks.service. Wi-Fi credentials are saved through Settings and are never part of this overlay.
- `chopin.yaml` configures PulseAudio's Android outputs at 48000 Hz. At 44100 Hz, Xiaomi's
  MiSound processing corrupts the heap and aborts PulseAudio. Direct speaker playback was
  heard by the user, and the setting is installed on the phone. Music still needs AppArmor.
- `etc/systemd/system/biometryd.service -> /dev/null` masks biometryd. Without AppArmor, biometryd 0.3.1 aborts
  on every request and takes the Settings app down with it. Unmask once AppArmor works.
- `90-chopin.conf` (ofono binder.d) + `OfonoPlugin: binder` make oFono use the MTK radio HAL, slot 1 only.
- `waydroid-container.service.d/` (`90-chopin.conf` + `chopin-setup.sh`) runs before Waydroid starts: creates
  Waydroid's own anbox-* binder devices, binds a copy of waydroid-net.sh without the CHECKSUM rule (kernel lacks it),
  and picks the rendering: with kernel aa4+ (Mali pid-namespace fix) Waydroid uses the Mali GPU, needs waydroid.cfg
  `[properties]` `ro.hardware.egl = mali`. If the cfg says `ro.hardware.egl = angle` (software fallback, also
  `ro.hardware.vulkan = pastel`, `ro.hardware.gralloc = default`), it writes an Android init file that removes the host
  Mali egl bind. waydroid.cfg is not in this overlay.

`phablet-home/` is NOT part of the rootfs image: copy it into /home/phablet by hand.
- `chopin-waydroid-icons` (+ user .path/.service units) shows the Android apps listed in
  `~/.config/chopin-waydroid-icons.list` among the Ubuntu Touch icons (UT's Waydroid hides all of them with
  NoDisplay=true and rewrites the files on every session start; the path unit flips them back).
- `chopin-waydroid-unstick` (+ user .service, enabled) watches Lomiri's log for 'appId= "Waydroid" is closing' (window
  swiped away, Android never exits, later taps queued forever) and runs `waydroid session stop`; Lomiri then starts Android.
  Undo: `systemctl --user disable --now chopin-waydroid-unstick`.
- `chopin-waydroid-session` (+ user .service, enabled 2026-11-18) keeps the Waydroid session running in the background
  so app taps skip the ~12 s Android boot. Waits if a session started by an app tap is running, then starts its own.
  Undo: `systemctl --user disable --now chopin-waydroid-session`. Android's composer is always tagged
  `--desktop_file_hint=Waydroid.desktop`, so all Android windows are one Lomiri app "Waydroid".
- `chopin-restart-android` (+ `.local/share/applications/chopin-restart-android.desktop`, icon in `.local/share/icons/`):
  "Restart Android" icon = `waydroid session stop`; chopin-waydroid-session restarts it (~19 s). Does NOT reliably
  bring Android windows back: the real cause is a qtmir bug fixed only in UT 24.04-2.x (qtmir MR !144/!147).
- `chopin-waydroid-launch <pkg>` (2026-11-18): Exec of the listed Android icons (set by chopin-waydroid-icons). Exits at
  once and runs `waydroid app launch` 0.5 s later, so Lomiri drops the icon's placeholder app before the Android window
  arrives (otherwise the window is attached to the placeholder and vanishes with it).
- `.local/lib/python3.12/site-packages/pyclip.py`: stand-in for the `pyclip` package so Waydroid shares the clipboard
  with Ubuntu Touch through content-hub. Needs the patched qtmir plugin (patches/qtmir/0002); install both with
  scripts/phone/chopin-clip-install.sh.
