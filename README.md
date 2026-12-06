# Ubuntu Touch for Poco X3 GT (`chopin`)

Ubuntu Touch 24.04-1.x port for the Xiaomi Poco X3 GT (`chopin`, MediaTek Dimensity 1100 / MT6893) using the **Halium 12 GSI**.

> **Required base firmware:** Stock MIUI 14 `V14.0.6.0.TKPMIXM` (Android 12 vendor / VNDK 31). This port maps `vendor_a` read-only from `super` and replaces `boot` and `userdata`—`super` is not modified.

## Status

See [plan/FEATURES.md](plan/FEATURES.md) for the full feature matrix.

**Working:**
- **Boot & UI:** Lomiri on Mali-G77 GPU (`MIR_ANDROID_FORCE_HWC2=1`), AppArmor enabled, rotation, manual + auto brightness, double-tap to wake, flashlight/torch, vibration (`aw8697` CONT mode).
- **Cellular:** VoLTE incoming/outgoing calls, two-way voice audio, proximity screen-off, SMS, 4G mobile data, carrier/signal reporting (both SIM slots enabled in config; tested on slot 1).
- **Camera & Audio:** Photo and video record/stop, loudspeaker, earphones, microphone.
- **Connectivity:** Wi-Fi (2.4 & 5 GHz), Bluetooth (pairing + audio), flight mode, USB SSH.
- **Power:** Deep sleep (`mem_sleep = deep`) with 7+ days standby.
- **Waydroid:** Android 13 with Mali GPU hardware acceleration.

**Broken / Untested:**
- **Broken:** Fingerprint reader (`biometryd` masked due to missing D-Bus method in UT 24.04-1.x), Ubuntu Touch recovery image (use fastboot).
- **Untested:** Outdoor GPS with a map app, NFC tag reading, Bluetooth call audio, hotspot, MMS, SIM PIN, ADB/MTP over USB.

## Install (prebuilt release)

Flashing `userdata` **wipes all data on the phone**. Back up your data first (and ideally your low-level partitions).

1. Make sure the phone is on stock **MIUI 14 `V14.0.6.0.TKPMIXM`** with an **unlocked bootloader**.
2. Download the release files (`halium-boot-aa8-avb.img` and `userdata.simg.zst`), then decompress `userdata.simg.zst`:
   ```sh
   unzstd userdata.simg.zst
   ```
3. Reboot to fastboot (`Volume Down + Power`), check the active slot (`fastboot getvar current-slot`), and flash:
   ```sh
   fastboot flash boot_b halium-boot-aa8-avb.img
   fastboot flash userdata userdata.simg
   fastboot reboot
   ```
   *(Flash `boot_a` instead if `current-slot` is `a`, or `boot` to target the active slot.)*

*(Optional)* For Waydroid desktop icon helpers, copy `ut-overlay/phablet-home/` into `/home/phablet/` on the phone.

## Build from source

1. Kernel patches (`patches/lineage/`) apply on top of the LineageOS `mt6893` 4.14 kernel; build with `scripts/build-kernel.sh` and pack with `scripts/make-boot-image.sh`.
2. Download the Ubuntu Touch `24.04-1.x-stable-v7` rootfs, Halium 12 GSI (`device-6294*.tar.xz`), and `initrd.img-touch-arm64` per checksums in `firmware/ubuntu-touch/`.
3. Build `build/ut/rootfs.img` and `build/ut/userdata.simg`:
   ```sh
   python3 scripts/make-ut-images.py
   ```
   (Add `tools/ssh/chopin_ed25519.pub` beforehand if you want your SSH key baked into `/home/phablet/.ssh/authorized_keys`.)
