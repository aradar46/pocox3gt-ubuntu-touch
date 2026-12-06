#!/bin/sh
# Build a chopin Ubuntu Touch boot image (header v2 + unsigned AVB footer). Writes nothing to the phone.
#
#   scripts/make-boot-image.sh <name> [--debug] [--kernel Image.gz]
#
# Output: build/ut/halium-boot-<name>.img and build/ut/halium-boot-<name>-avb.img (the one to flash).
# Parts: stock header + stock DTB (build/stock-boot/), Halium dynparts initramfs (firmware/), our kernel
# (default build/kernel-out-halium/arch/arm64/boot/Image.gz).
# --debug adds init=/usr/local/sbin/early-debug-init: a root telnet shell on USB with NO password,
# started before systemd. Only for debugging, never for real use.
set -eu
cd "$(dirname "$0")/.."

[ $# -ge 1 ] || { sed -n 4,10p "$0"; exit 1; }
NAME=$1; shift
KERNEL=build/kernel-out-halium/arch/arm64/boot/Image.gz
DEBUG=0
while [ $# -gt 0 ]; do
    case $1 in
        --debug) DEBUG=1 ;;
        --kernel) KERNEL=$2; shift ;;
        *) echo "unknown option $1" >&2; exit 1 ;;
    esac
    shift
done

PARTS=build/stock-boot
INITRD=firmware/ubuntu-touch/halium-initrd-dynparts/initrd.img-touch-arm64
CMDLINE="bootopt=64S3,32N2,64N2 buildvariant=user console=tty0 systemd.unified_cgroup_hierarchy=0"
[ $DEBUG = 1 ] && CMDLINE="$CMDLINE init=/usr/local/sbin/early-debug-init"
OUT=build/ut/halium-boot-$NAME

for f in "$PARTS/header.json" "$PARTS/dtb" "$INITRD" "$KERNEL"; do
    [ -f "$f" ] || { echo "missing $f" >&2; exit 1; }
done
[ -e "$OUT-avb.img" ] && { echo "$OUT-avb.img exists; pick a new name" >&2; exit 1; }

python3 scripts/bootimg.py repack "$PARTS" "$OUT.img" \
    --kernel "$KERNEL" --ramdisk "$INITRD" --dtb "$PARTS/dtb" --cmdline "$CMDLINE"
python3 scripts/bootimg.py addavb "$OUT.img" "$OUT-avb.img"
echo "kernel : $(strings "$KERNEL" 2>/dev/null | grep -m1 'Linux version' || zcat "$KERNEL" | strings | grep -m1 'Linux version')"
echo "cmdline: $CMDLINE"
sha256sum "$OUT-avb.img"
