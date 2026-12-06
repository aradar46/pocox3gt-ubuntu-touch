#!/usr/bin/env python3
"""Convert Android ueventd.rc device lines to udev rules (UBports 70-<device>.rules format).

    scripts/ueventd-to-udev.py <ueventd.rc> [--init-rc FILE ...] [--only REGEX] [--extra "name mode user group" ...]

--init-rc also reads "chmod MODE /dev/X" + "chown USER GROUP /dev/X" pairs from vendor init .rc files: under
Halium those commands never reach the host's device nodes either.

Writes the rules to stdout. Users/groups are written as numeric Android IDs (AIDs), because several
Android names (media, camera, wifi, graphics, nfc, ...) don't exist under that name on Ubuntu Touch,
and udev ignores an unknown name. An unknown name stops the script: add it from AOSP
system/core/libcutils/include/private/android_filesystem_config.h, don't guess.
Only plain /dev/<name> lines are converted (no subdirectories, no sysfs lines).
"""
import argparse
import re
import sys

AID = {  # AOSP android_filesystem_config.h
    "root": 0, "system": 1000, "radio": 1001, "bluetooth": 1002, "graphics": 1003, "input": 1004,
    "audio": 1005, "camera": 1006, "log": 1007, "compass": 1008, "mount": 1009, "wifi": 1010,
    "adb": 1011, "install": 1012, "media": 1013, "dhcp": 1014, "sdcard_rw": 1015, "vpn": 1016,
    "keystore": 1017, "usb": 1018, "drm": 1019, "mdnsr": 1020, "gps": 1021, "media_rw": 1023,
    "mtp": 1024, "nfc": 1027, "audioserver": 1041, "cameraserver": 1047, "secure_element": 1068,
    "shell": 2000,
}


def aid(name, where):
    if name not in AID:
        sys.exit(f"unknown Android user/group '{name}' in: {where}")
    return AID[name]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ueventd")
    ap.add_argument("--only", help="regex on the device name (without /dev/); file lines only, not --extra")
    ap.add_argument("--init-rc", action="append", default=[], help="vendor init .rc file with chown/chmod /dev lines")
    ap.add_argument("--extra", action="append", default=[],
                    help='extra device as "name mode user group" (e.g. from an init .rc chown/chmod)')
    a = ap.parse_args()

    entries = []
    for line in open(a.ueventd, encoding="utf-8", errors="replace"):
        line = line.split("#", 1)[0].strip()
        m = re.match(r"^/dev/(\S+)\s+(0?[0-7]{3,4})\s+(\S+)\s+(\S+)$", line)
        if m and "/" not in m.group(1) and not (a.only and not re.search(a.only, m.group(1))):
            entries.append((m.group(1), m.group(2), m.group(3), m.group(4), line))
    modes, owners = {}, {}
    for rc in a.init_rc:
        for line in open(rc, encoding="utf-8", errors="replace"):
            t = line.split("#", 1)[0].split()
            if len(t) == 3 and t[0] == "chmod" and t[2].startswith("/dev/") and "/" not in t[2][5:]:
                modes[t[2][5:]] = t[1]
            elif len(t) == 4 and t[0] == "chown" and t[3].startswith("/dev/") and "/" not in t[3][5:]:
                owners[t[3][5:]] = (t[1], t[2])
    for n in sorted(set(modes) | set(owners)):
        if a.only and not re.search(a.only, n):
            continue
        if n not in modes or n not in owners:
            sys.exit(f"/dev/{n}: init .rc has only chmod or only chown; check by hand")
        entries.append((n, modes[n], owners[n][0], owners[n][1], f"init.rc chmod/chown /dev/{n}"))
    for e in a.extra:
        n, mode, u, g = e.split()
        entries.append((n, mode, u, g, "--extra " + e))

    for name, mode, user, group, src in entries:
        print(f'ACTION=="add", KERNEL=="{name}", OWNER="{aid(user, src)}", GROUP="{aid(group, src)}", '
              f'MODE="{int(mode, 8):04o}"')


if __name__ == "__main__":
    main()
