#!/usr/bin/env python3
"""Unpack / repack Android boot images, header version 2.

Written for chopin (Poco X3 GT), whose stock boot.img is:
  header_version 2, page_size 2048,
  kernel  @ 0x40080000, ramdisk @ 0x51100000, dtb @ 0x47c80000,
  cmdline "bootopt=64S3,32N2,64N2 buildvariant=user"

The DTB lives in its own section (not appended to the kernel), so a port can
replace only the kernel and keep the stock DTB and ramdisk byte-for-byte.

Usage:
  bootimg.py unpack <boot.img> <outdir>
  bootimg.py repack <outdir> <new-boot.img> [--kernel FILE] [--ramdisk FILE] [--dtb FILE] [--cmdline STR]

repack reads header.json from <outdir> and reuses every stock field and
section unless explicitly overridden, so nothing is silently invented.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

HDR = 1660  # v2 header size


def pad(n, page):
    r = n % page
    return b"\0" * (page - r) if r else b""


def unpack(img_path, outdir):
    d = Path(img_path).read_bytes()
    if d[:8] != b"ANDROID!":
        sys.exit("not an Android boot image")
    (ks, ka, rs, ra, ss, sa, ta, ps, hv, osv) = struct.unpack("<10I", d[8:48])
    if hv != 2:
        sys.exit(f"this script handles header_version 2, got {hv}")
    name = d[48:64].rstrip(b"\0").decode()
    cmdline = d[64:576].rstrip(b"\0").decode()
    extra = d[608:1632].rstrip(b"\0").decode()
    rdtbo_sz, rdtbo_off = struct.unpack("<IQ", d[1632:1644])
    (hdr_size,) = struct.unpack("<I", d[1644:1648])
    dtb_sz, dtb_addr = struct.unpack("<IQ", d[1648:1660])

    o = Path(outdir)
    o.mkdir(parents=True, exist_ok=True)

    # sections are page-aligned, in order: header, kernel, ramdisk, second, recovery_dtbo, dtb
    off = ps
    for nm, sz in (("kernel", ks), ("ramdisk", rs), ("second", ss),
                   ("recovery_dtbo", rdtbo_sz), ("dtb", dtb_sz)):
        if sz:
            (o / nm).write_bytes(d[off:off + sz])
            off += sz + (len(pad(sz, ps)))

    meta = dict(header_version=hv, page_size=ps, kernel_addr=ka, ramdisk_addr=ra,
                second_addr=sa, tags_addr=ta, os_version=osv, name=name,
                cmdline=cmdline, extra_cmdline=extra, dtb_addr=dtb_addr,
                sizes=dict(kernel=ks, ramdisk=rs, second=ss,
                           recovery_dtbo=rdtbo_sz, dtb=dtb_sz))
    (o / "header.json").write_text(json.dumps(meta, indent=2))
    print(f"unpacked to {o}/")
    for k, v in meta["sizes"].items():
        if v:
            print(f"  {k:14s} {v:>10d} bytes")


def repack(outdir, newimg, over):
    o = Path(outdir)
    m = json.loads((o / "header.json").read_text())
    ps = m["page_size"]
    if over.get("cmdline") is not None:
        m["cmdline"] = over["cmdline"]
    if len(m["cmdline"].encode()) >= 512:
        sys.exit("cmdline must be under 512 bytes (header v2 field size)")

    def section(nm):
        p = Path(over[nm]) if over.get(nm) else (o / nm)
        return p.read_bytes() if p.exists() else b""

    kernel, ramdisk, dtb = section("kernel"), section("ramdisk"), section("dtb")
    second = (o / "second").read_bytes() if (o / "second").exists() else b""
    rdtbo = (o / "recovery_dtbo").read_bytes() if (o / "recovery_dtbo").exists() else b""

    h = bytearray(HDR)
    h[0:8] = b"ANDROID!"
    struct.pack_into("<10I", h, 8, len(kernel), m["kernel_addr"], len(ramdisk),
                     m["ramdisk_addr"], len(second), m["second_addr"],
                     m["tags_addr"], ps, m["header_version"], m["os_version"])
    h[48:48 + len(m["name"])] = m["name"].encode()
    h[64:64 + len(m["cmdline"])] = m["cmdline"].encode()
    h[608:608 + len(m["extra_cmdline"])] = m["extra_cmdline"].encode()
    struct.pack_into("<IQ", h, 1632, len(rdtbo), 0)
    struct.pack_into("<I", h, 1644, HDR)
    struct.pack_into("<IQ", h, 1648, len(dtb), m["dtb_addr"])

    # id[] is a SHA1 over each section followed by its little-endian length,
    # in the order mkbootimg writes them. Some bootloaders check it, so compute
    # it rather than leaving zeros. Verified: regenerating it from the stock
    # sections reproduces the stock image's id byte-for-byte.
    sha = hashlib.sha1()
    for blob in (kernel, ramdisk, second):
        sha.update(blob)
        sha.update(struct.pack("<I", len(blob)))
    if m["header_version"] > 0:
        sha.update(rdtbo)
        sha.update(struct.pack("<I", len(rdtbo)))
    if m["header_version"] > 1:
        sha.update(dtb)
        sha.update(struct.pack("<I", len(dtb)))
    h[576:596] = sha.digest()

    out = bytearray(bytes(h) + pad(HDR, ps))
    for blob in (kernel, ramdisk, second, rdtbo, dtb):
        if blob:
            out += blob + pad(len(blob), ps)
    Path(newimg).write_bytes(bytes(out))
    print(f"wrote {newimg}  ({len(out)} bytes)")
    print(f"  kernel  {len(kernel):>10d}  ramdisk {len(ramdisk):>10d}  dtb {len(dtb):>10d}")


def add_avb(img_path, out_path, partition_name="boot",
            partition_size=0x8000000, salt=None):
    """Append an UNSIGNED AVB vbmeta blob + AVBf footer, the way TWRP does on chopin.

    chopin's bootloader will not boot an image with no AVB metadata, but it does
    NOT require the metadata to be signed: twrp-3.7.0_11-0-chopin.img uses
    algorithm_type=0 and boots with the stock vbmeta untouched. So we reproduce
    that layout rather than modifying vbmeta (which bootloops this device).

    Layout written:
      [image][pad to 4096][AVB0 vbmeta][pad][AVBf footer at partition_size-64]
    """
    img = Path(img_path).read_bytes()
    image_size = len(img)
    if salt is None:
        salt = hashlib.sha256(img).digest()      # deterministic, 32 bytes
    digest = hashlib.sha256(salt + img).digest()

    # --- AvbHashDescriptor (tag 2) ---------------------------------------
    pname = partition_name.encode()
    body = struct.pack(">Q", image_size)                  # image_size
    body += b"sha256".ljust(32, b"\0")                    # hash_algorithm[32]
    body += struct.pack(">IIII", len(pname), len(salt), len(digest), 0)
    body += b"\0" * 60                                    # reserved[60]
    body += pname + salt + digest
    body += b"\0" * (-len(body) % 8)                      # pad to 8
    desc = struct.pack(">QQ", 2, len(body)) + body

    aux = desc
    aux += b"\0" * (-len(aux) % 64)                       # aux block pads to 64

    # --- AvbVBMetaImageHeader (256 bytes, big-endian) --------------------
    h = bytearray(256)
    h[0:4] = b"AVB0"
    struct.pack_into(">II", h, 4, 1, 0)                   # required libavb 1.0
    struct.pack_into(">QQ", h, 12, 0, len(aux))           # auth block = 0 (unsigned)
    struct.pack_into(">I", h, 28, 0)                      # algorithm_type = 0
    # hash_offset/size and signature_offset/size live in the auth block, which is
    # empty for an unsigned image, so they stay zero (matches TWRP bytes 32..64).
    # avbtool still points the empty public-key sections just past the
    # descriptors rather than leaving them at 0 -- TWRP has 0x198 here -- so do
    # the same.
    struct.pack_into(">QQ", h, 64, len(desc), 0)          # public_key offset, size
    struct.pack_into(">QQ", h, 80, len(desc), 0)          # public_key_metadata off, size
    struct.pack_into(">QQ", h, 96, 0, len(desc))          # descriptors offset, size
    struct.pack_into(">Q", h, 112, 0)                     # rollback_index
    struct.pack_into(">II", h, 120, 0, 0)                 # flags, rollback_index_location
    rel = b"avbtool 1.1.0"
    h[128:128 + len(rel)] = rel                           # release_string[48]

    vbmeta = bytes(h) + aux

    # --- assemble ---------------------------------------------------------
    out = bytearray(img)
    out += b"\0" * (-len(out) % 4096)                     # vbmeta starts 4096-aligned
    vbmeta_offset = len(out)
    out += vbmeta
    if partition_size - 64 < len(out):
        sys.exit(f"image too big: {len(out)} > {partition_size - 64}")
    out += b"\0" * (partition_size - 64 - len(out))

    foot = bytearray(64)
    foot[0:4] = b"AVBf"
    struct.pack_into(">II", foot, 4, 1, 0)
    struct.pack_into(">QQQ", foot, 12, image_size, vbmeta_offset, len(vbmeta))
    out += bytes(foot)

    Path(out_path).write_bytes(bytes(out))
    print(f"wrote {out_path}  ({len(out)} bytes = partition size)")
    print(f"  image_size    {image_size}")
    print(f"  vbmeta_offset {vbmeta_offset}  vbmeta_size {len(vbmeta)}  (unsigned)")
    print(f"  salt          {salt.hex()[:32]}...")
    print(f"  digest        {digest.hex()[:32]}...")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "unpack":
        unpack(a[1], a[2])
    elif len(a) >= 3 and a[0] == "addavb":
        add_avb(a[1], a[2])
    elif len(a) >= 3 and a[0] == "repack":
        over = {}
        rest = a[3:]
        for i, t in enumerate(rest):
            if t in ("--kernel", "--ramdisk", "--dtb", "--cmdline"):
                over[t[2:]] = rest[i + 1]
        repack(a[1], a[2], over)
    else:
        sys.exit(__doc__)
