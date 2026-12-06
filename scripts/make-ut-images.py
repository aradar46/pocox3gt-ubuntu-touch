#!/usr/bin/env python3
"""Build the Ubuntu Touch images for chopin (Halium 12, rootfs.img-on-userdata layout).

Writes nothing to the phone. Output in build/ut/:
  rootfs.img      ext4, = UT rootfs + Halium 12 Android image + ut-overlay/system/ + phablet ssh key
  userdata.simg   sparse ext4 for `fastboot flash userdata`, containing /rootfs.img and /android-rootfs.img
With --debug the names get a "-debug" suffix and ut-overlay/debug/ + a static busybox are added:
an early root telnet shell on USB with NO password. Only for debugging.

The Android image goes to /android-rootfs.img on userdata: with rootfs.img on userdata ("halium" layout)
the initramfs mounts the GSI only from there. A copy also stays inside rootfs.img, as on the phone today.

Why this layout: the Halium "dynparts" initramfs mounts /rootfs.img from userdata and maps
vendor out of `super` read-only, so `super` is never written (see plan/PLAN.md, Phase 5).

ext4 features: the initramfs ships e2fsck 1.43.4 (2017) and the kernel is 4.14, so the
newer defaults of this host's mke2fs (orphan_file, metadata_csum, 64bit) are switched off,
the same set halium-install used. 4 KiB blocks because the initramfs resize check assumes it.

Usage: scripts/make-ut-images.py [--debug]   (no root needed; mke2fs reads the tarball directly)
"""
import argparse
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FW = ROOT / "firmware/ubuntu-touch/24.04-1.x-stable-v7"
ROOTFS_TAR = next(FW.glob("rootfs-*.tar.xz"))
ANDROID_TAR = next(FW.glob("device-6294*.tar.xz"))   # Halium 12 GSI (from mimameid_h12 stable v7)
OVERLAY = ROOT / "ut-overlay/system"
DEBUG_OVERLAY = ROOT / "ut-overlay/debug"     # DEBUG ONLY, added with --debug
GSI_MEMBER = "system/var/lib/lxc/android/android-rootfs.img"
PUBKEY = ROOT / "tools/ssh/chopin_ed25519.pub"
INITRD = ROOT / "firmware/ubuntu-touch/halium-initrd-dynparts/initrd.img-touch-arm64"
OUT = ROOT / "build/ut"

ROOTFS_SIZE = "4096M"
USERDATA_SIZE = "6G"      # initramfs grows it to the full partition on first boot
EXT4_OPTS = ["-t", "ext4", "-b", "4096",
             "-O", "^metadata_csum,^metadata_csum_seed,^64bit,^orphan_file"]
PHABLET = 32011


def norm(name):
    """'system/./usr/bin/x' or 'system/var/x' -> 'usr/bin/x'. Returns None for non-system entries."""
    if not name.startswith("system/"):
        return None
    n = name[len("system/"):]
    while n.startswith("./"):
        n = n[2:]
    return n.rstrip("/")


def initrd_file(name):
    """Read one file out of the gzip'd newc cpio initramfs (used for its static busybox)."""
    import gzip
    b = gzip.decompress(INITRD.read_bytes())
    i, want, data = 0, None, {}
    while i < len(b):
        assert b[i:i + 6] in (b"070701", b"070702"), "not a newc cpio"
        f = [int(b[i + 6 + 8 * k:i + 14 + 8 * k], 16) for k in range(13)]
        ino, fsize, nsize = f[0], f[6], f[11]
        nm = b[i + 110:i + 110 + nsize - 1].decode()
        i = (i + 110 + nsize + 3) & ~3
        if nm == "TRAILER!!!":
            break
        if nm == name:
            want = ino
        if fsize:                      # hard links: only one entry of an inode carries the data
            data[ino] = b[i:i + fsize]
        i = (i + fsize + 3) & ~3
    if want is None or want not in data:
        sys.exit(f"{name} not found in {INITRD}")
    return data[want]


def overlay_members(debug):
    """TarInfo + data for ut-overlay/, the debug parts (if asked) and the ssh key, keyed by image path."""
    items = {}
    roots = [OVERLAY, DEBUG_OVERLAY] if debug else [OVERLAY]
    found = sorted((p.relative_to(r).as_posix(), p) for r in roots for p in r.rglob("*"))
    for rel, p in found:                 # sorted by image path: parents before children
        if rel in items:
            if p.is_dir() and items[rel][0].isdir():
                continue                 # same dir in both overlays
            sys.exit(f"{rel} is in both ut-overlay/system and ut-overlay/debug")
        ti = tarfile.TarInfo(rel)
        ti.uid = ti.gid = 0
        if p.is_symlink():
            ti.type, ti.mode, ti.linkname = tarfile.SYMTYPE, 0o777, os.readlink(p)
            items[rel] = (ti, None)
        elif p.is_dir():
            ti.type, ti.mode = tarfile.DIRTYPE, 0o755
            items[rel] = (ti, None)
        else:
            data = p.read_bytes()
            ti.size, ti.mode = len(data), (0o755 if p.stat().st_mode & 0o111 else 0o644)
            items[rel] = (ti, data)
    if debug:
        # DEBUG ONLY: static busybox with telnetd for /usr/local/sbin/early-debug.sh
        bb = initrd_file("bin/busybox")
        t = tarfile.TarInfo("usr/local/sbin/busybox-dbg")
        t.size, t.mode, t.uid, t.gid = len(bb), 0o755, 0, 0
        items[t.name] = (t, bb)
    if PUBKEY.exists():
        key = PUBKEY.read_bytes()
        d = tarfile.TarInfo("home/phablet/.ssh")
        d.type, d.mode, d.uid, d.gid = tarfile.DIRTYPE, 0o700, PHABLET, PHABLET
        items[d.name] = (d, None)
        f = tarfile.TarInfo("home/phablet/.ssh/authorized_keys")
        f.size, f.mode, f.uid, f.gid = len(key), 0o600, PHABLET, PHABLET
        items[f.name] = (f, key)
    return items


def resolve(n, links):
    """Follow symlinked parent dirs, like `tar -x` does. The rootfs has e.g. a late
    'lib/modules/' entry while 'lib' is a symlink to 'usr/lib'; mke2fs would fail on it."""
    parts = n.split("/")
    for k in range(1, len(parts)):
        anc = "/".join(parts[:k])
        if anc in links:
            tgt = links[anc]
            base = tgt.lstrip("/") if tgt.startswith("/") else os.path.normpath(
                os.path.join(os.path.dirname(anc), tgt))
            return resolve(base + "/" + "/".join(parts[k:]), links)
    return n


def stream_tar(out, debug):
    over = overlay_members(debug)
    seen = set()
    links = {}       # symlink path -> target, for resolve()
    counts = {"rootfs": 0, "android": 0, "overlay": 0, "skipped_dup": 0}
    with tarfile.open(fileobj=out, mode="w|", format=tarfile.PAX_FORMAT) as dst:
        for label, src in (("rootfs", ROOTFS_TAR), ("android", ANDROID_TAR)):
            with tarfile.open(src, mode="r|xz") as tin:
                for ti in tin:
                    n = norm(ti.name)
                    if not n:            # "system/" root itself, or partitions/
                        continue
                    n = resolve(n, links)
                    # overlay FILES replace rootfs files; overlay DIRS never replace rootfs dirs
                    if (n in over and not over[n][0].isdir()) or n in seen:
                        counts["skipped_dup"] += 1
                        continue
                    ti.name = n
                    if ti.islnk():
                        ti.linkname = resolve(norm(ti.linkname), links)
                    if ti.issym():
                        links[n] = ti.linkname
                    data = tin.extractfile(ti) if ti.isreg() else None
                    dst.addfile(ti, data)
                    seen.add(n)
                    counts[label] += 1
        for n, (ti, data) in over.items():   # sorted: parents before children
            if ti.isdir() and n in seen:
                continue                     # keep the rootfs's own dir entry and permissions
            dst.addfile(ti, io.BytesIO(data) if data is not None else None)
            counts["overlay"] += 1
    return counts


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--debug", action="store_true",
                    help="add the passwordless USB root shell (ut-overlay/debug/). Debugging only.")
    args = ap.parse_args()
    sfx = "-debug" if args.debug else ""
    OUT.mkdir(parents=True, exist_ok=True)
    rootfs = OUT / f"rootfs{sfx}.img"
    rootfs.unlink(missing_ok=True)

    print(f"rootfs : {ROOTFS_TAR.name}\nandroid: {ANDROID_TAR.name}\noverlay: {OVERLAY}")
    p = subprocess.Popen(["mke2fs", "-q", "-F", *EXT4_OPTS, "-L", "rootfs",
                          "-d", "-", str(rootfs), ROOTFS_SIZE], stdin=subprocess.PIPE)
    counts = stream_tar(p.stdin, args.debug)
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("mke2fs (rootfs) failed")
    print("entries:", counts)
    run(["e2fsck", "-fn", str(rootfs)], stdout=subprocess.DEVNULL)

    raw = OUT / f"userdata{sfx}.raw"
    raw.unlink(missing_ok=True)
    # Feed rootfs.img through a one-file tarball so it is owned by root (mke2fs -d DIR keeps host uid).
    p = subprocess.Popen(["mke2fs", "-q", "-F", *EXT4_OPTS, "-L", "userdata", "-d", "-",
                          str(raw), USERDATA_SIZE], stdin=subprocess.PIPE)
    with tarfile.open(fileobj=p.stdin, mode="w|", format=tarfile.PAX_FORMAT) as t:
        with open(rootfs, "rb") as f:
            ti = tarfile.TarInfo("rootfs.img")
            ti.size, ti.mode, ti.uid, ti.gid = rootfs.stat().st_size, 0o644, 0, 0
            t.addfile(ti, f)
        with tarfile.open(ANDROID_TAR, mode="r|xz") as tin:
            for gi in tin:
                if gi.name.lstrip("./") == GSI_MEMBER:
                    ti = tarfile.TarInfo("android-rootfs.img")
                    ti.size, ti.mode, ti.uid, ti.gid = gi.size, 0o644, 0, 0
                    t.addfile(ti, tin.extractfile(gi))
                    break
            else:
                sys.exit(f"{GSI_MEMBER} not found in {ANDROID_TAR.name}")
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("mke2fs (userdata) failed")
    run(["e2fsck", "-fn", str(raw)], stdout=subprocess.DEVNULL)
    simg = OUT / f"userdata{sfx}.simg"
    simg.unlink(missing_ok=True)
    run(["img2simg", str(raw), str(simg)])
    raw.unlink()
    print("done:", rootfs, simg)


if __name__ == "__main__":
    main()
