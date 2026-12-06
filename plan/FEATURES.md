# What works: Ubuntu Touch on Poco X3 GT (chopin)

State on 2026-12-06, image `halium-boot-aa8-avb.img` (on the phone), Ubuntu Touch 24.04-1.x (patched qtmir + ofono).

| Mark | Meaning |
|---|---|
| ✅ | Works. The user tested it by hand, or it was proven on the phone (log/test named in the note). |
| 🟡 | Partly works, or works at system level but not tested by hand. |
| ❌ | Broken or missing. |
| ❔ | Not tested yet. |
| ➖ | Not applicable / no hardware. |

Update this file when something changes. Details and root causes: [PLAN.md](PLAN.md), [DEVICE.md](DEVICE.md).

## Actors

| Feature | Status | Note |
|---|---|---|
| Manual brightness | ✅ | Backlight driver present (`/sys/class/leds/lcd-backlight`, 0–2047). Slider not tested by hand. |
| Notification LED | ➖ | No notification LED found: `/sys/class/leds` has only the backlight and flash/torch LEDs. |
| Torchlight | ✅ | 2026-11-18: user confirmed the indicator Flashlight switch. `torch-light0` = rear LED; udev `90-chopin-torch.rules` (group video) + chopin.yaml `FlashlightSysfsPath`. |
| Vibration | 🟡 | 2026-11-18: motor works (user felt it via driver sysfs). hfd sends FF_RUMBLE, which the aw8697 driver ignored. RAM-loop mode (effect 10) vibrates but plays an audible tone; CONT mode is clean (user A/B/C test). aa8 (on the phone since 2026-11-19, patches 0013+0014): hfd vibrate plays in CONT mode (driver log, 3/3). User hand check pending. |

## Camera

| Feature | Status | Note |
|---|---|---|
| Flashlight | ❔ | Same LEDs as torch. Not tested. |
| Photo | ✅ | User took a photo (aa1). |
| Switching between cameras | ❔ | Not tested. |
| Video | ✅ | 2026-11-29 user: record + stop works. Fixes: `/dev/vcu` perms, camera_service LD_PRELOAD shim (no AudioFlinger), Waydroid never freezes (frozen Waydroid blocked camera open). |

## Cellular

| Feature | Status | Note |
|---|---|---|
| Change audio routings | 🟡 | Log shows earpiece → speaker switch during a call. Not confirmed by ear. |
| Incoming, outgoing calls | ✅ | 2026-11-29 user: incoming and outgoing work (test SIM, VoLTE), ofonod no crash. |
| Carrier info, signal strength | ✅ | Carrier name works ("test SIM"). Signal strength fixed 2026-11-15: oFono `radioInterface = 1.4` (MTK rild rejected 1.2 signal reports); oFono reports Strength 48. Bars not yet checked by eye. |
| Data connection | ✅ | 4G data: user confirmed; HTTPS over the mobile interface alone tested. |
| Dual SIM functionality | 🟡 | 2026-11-29: both slots enabled again after the ofonod use-after-free fix (5/5 starts, no crash, /ril_0 and /ril_1 Online). Two SIMs not tested by hand. |
| MMS in, out | ❔ | Not tested. MMS context exists (APN carrier APN). |
| PIN unlock | ❔ | Not tested (test SIM has no PIN). |
| SMS in, out | ✅ | User confirmed. |
| Voice in calls | ✅ | 2026-11-29 user: both sides hear each other clearly. |
| LTE calling (VoLTE) | ✅ | Calls run over IMS/VoLTE; in/out and two-way audio confirmed 2026-11-29. |
| Volume control in calls | ❔ | Not tested. |

## Endurance

| Feature | Status | Note |
|---|---|---|
| 24+ hours battery lifetime | ✅ | User confirmed deep sleep standby over 7 days. |
| 7+ days stability | ✅ | User confirmed standby over 7 days. |

## GPU

| Feature | Status | Note |
|---|---|---|
| Boot into UI | ✅ | Lomiri with Mali-G77 GPU. Needs `MIR_ANDROID_FORCE_HWC2=1` and the vndservicemanager fix on the AppArmor kernel. |
| Hardware video playback | ❔ | Not tested. |

## Misc

| Feature | Status | Note |
|---|---|---|
| AppArmor patches | ✅ | Kernel patch 0007, 27 profiles in enforce mode. `apparmor.service` itself still fails (cache helper), profiles load anyway. |
| Battery percentage | ✅ | `/sys/class/power_supply/battery/capacity` correct, shown in UI. |
| Reset to factory defaults | ❔ | Not tested. |
| Offline charging | 🟡 | Charging boot exists (charger mode), but it remounts storage read-only by design; not checked that it shows a charging screen. |
| Online charging | ✅ | Status "Charging". Slow on PC USB (500 mA). User saw "17 hours until full" on screen: not checked yet. |
| Recovery image | ❌ | No Ubuntu Touch recovery made. Way back is fastboot only. |
| RTC time | ✅ | RTC and system clock in sync (timedatectl). |
| SD card storage | ❔ | Not tested. Check whether this model has a card slot. |
| Shutdown / Reboot | ✅ | Reboot used many times. Shutdown works (logind power-off seen). |
| Waydroid | ✅ | 2026-11-15: Android 13 runs on the Mali GPU (kernel aa4, egl = mali); user: works very good. Telegram, Brave, F-Droid, Aurora Store installed; icons in the UT app list open apps (chopin-waydroid-launch). Swiping the Android window away breaks taps until "Restart Android" (qtmir bug, fixed in 24.04-2.x). No Google services (Gemini app won't work). Mic inside Android apps: user says it doesn't work; Telegram/Brave had no RECORD_AUDIO permission, retest pending. Clipboard UT <-> Android: does NOT work (user test 2026-11-19). Android 13 Waydroid copies via its composer's Wayland clipboard into Mir 1.8; UT apps use content-hub; nothing links the two. |
| Wireless External monitor | ❔ | Not tested. |

## Network

| Feature | Status | Note |
|---|---|---|
| Bluetooth | ✅ | User confirmed (pairing + audio). Needs aa2 kernel + bluebinder feature mask. Bluetooth call audio (SCO) not tested. |
| Flight mode | ✅ | User confirmed. Turning it off brings the modem back online (oFono Online = 1, LTE registered). |
| Hotspot | ❔ | Not tested. `ap0` is set unmanaged in NetworkManager, so probably needs work. |
| NFC | 🟡 | 2026-11-18: UT has nfcd + nfcd-binder-plugin; ST HAL runs; nfcd finds adapter /nfc0 (enabled, not powered). Settings > NFC is an on/off toggle; with it on, nfcd stays up (adapter enabled, powered only while polling). Tag/card test pending. |
| WiFi | ✅ | 2.4 and 5 GHz, reconnects after reboot. |

## Sensors

| Feature | Status | Note |
|---|---|---|
| Automatic brightness | ✅ | 2026-11-18: user enabled it (Settings > Battery > Display brightness) and it reacts to light. repowerd `config-chopin.xml` (default + auto on + hammerhead lux table). |
| Double touch to wake | ✅ | 2026-11-18, aa6: user confirmed. Kernel patch 0012 adds `/sys/class/touch/touch_dev/double_tap`; chopin.yaml `DoubleTapToWake`; switch in Settings > Gestures. |
| Fingerprint reader | ❌ | biometryd 0.3.1 crashes (needs a D-Bus method this UT release lacks); masked so Settings works. Low priority. |
| GPS | ❔ | 2026-11-18: udev `90-chopin-gps.rules` gives gpsdl*/gps_emi to group gps (mnld runs as gps). Chip now starts (mnld opens gpsdl0, EPO loads). Outdoor test with `lomiri-location-serviced-cli --test` was inconclusive (test harness, not GPS); retest with a map app. |
| Proximity | ✅ | Screen turns off at the ear during calls (user, 2026-11-29). |
| Deep sleep (suspend) | ✅ | User confirmed deep sleep works with 7+ days standby (`mem_sleep = deep` via `90-chopin-sleep.conf`, NFC wakeup off via `90-chopin-nfc-wakeup.rules`). |
| Rotation | ✅ | User confirmed. |
| Touchscreen | ✅ | Novatek NT36672C, user confirmed. |

## Sound

| Feature | Status | Note |
|---|---|---|
| Earphones | ✅ | User confirmed. A headset-detect input (`ACCDET`) exists. |
| Loudspeaker | ✅ | Music plays (PulseAudio at 48 kHz). |
| Microphone | ✅ | 2026-11-18: parecord 5 s + paplay, user heard their voice. In calls see "Voice in calls". |
| Volume control | ✅ | User confirmed 2026-11-15. |

## USB

| Feature | Status | Note |
|---|---|---|
| ADB access | ❔ | `adbd` installed, not tested. Current USB mode is developer mode (network + ssh). |
| MTP access | ❔ | Not tested. |
| ssh over USB (extra) | ✅ | `phablet@10.15.19.82` with the project key. |
