#!/bin/sh
# Waydroid on chopin (Halium 12). Runs as root before waydroid-container starts.
# Safe to run more than once.
set -e

# 1. Waydroid needs its own binder devices; the host Android (Halium) already uses
#    binder/hwbinder/vndbinder. Create anbox-* in binderfs (nothing on UT does this).
python3 -I - <<'PY'
import fcntl, struct
req = (3 << 30) | (264 << 16) | (98 << 8) | 1   # BINDER_CTL_ADD
with open("/dev/binderfs/binder-control", "rb") as fd:
    for n in ("anbox-binder", "anbox-vndbinder", "anbox-hwbinder"):
        try:
            fcntl.ioctl(fd.fileno(), req, struct.pack("256sII", n.encode(), 0, 0))
        except FileExistsError:
            pass
PY
for n in anbox-binder anbox-vndbinder anbox-hwbinder; do
    ln -sf /dev/binderfs/$n /dev/$n
done

# 2. The kernel lacks CONFIG_NETFILTER_XT_TARGET_CHECKSUM, so the CHECKSUM rule in
#    waydroid-net.sh fails and the whole network setup aborts. Bind a copy without
#    that rule over it. The copy lives in /var/lib/waydroid because /run is noexec.
F=/usr/lib/waydroid/data/scripts/waydroid-net.sh
C=/var/lib/waydroid/waydroid-net-nochecksum.sh
if ! findmnt -n "$F" >/dev/null; then
    sed '/CHECKSUM --checksum-fill/s/^/: #/' "$F" > "$C"
    chmod 755 "$C"
    mount --bind "$C" "$F"
fi

# 3. Rendering. Default (since kernel aa4, Mali pid-namespace fix): the phone's Mali GPU, waydroid.cfg
#    [properties] ro.hardware.egl = mali (host gralloc, host /vendor/lib*/egl bound in by Waydroid).
#    Fallback: software rendering with ANGLE from Waydroid's vendor image (ro.hardware.egl = angle,
#    ro.hardware.vulkan = pastel, ro.hardware.gralloc = default). Then the host egl bind must go:
#    Android init removes it at early-init, before surfaceflinger starts.
R=/var/lib/waydroid/overlay/vendor/etc/init
if grep -q '^ro.hardware.egl = angle' /var/lib/waydroid/waydroid.cfg; then
    mkdir -p "$R"
    cat > "$R/chopin-angle.rc" <<'RC'
on early-init
    umount /vendor/lib64/egl
    umount /vendor/lib/egl
RC
    chmod 644 "$R/chopin-angle.rc"
else
    rm -f "$R/chopin-angle.rc"
fi
