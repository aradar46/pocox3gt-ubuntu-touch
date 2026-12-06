#!/usr/bin/env bash
# Build the chopin kernel from Xiaomi's source.
#
# Phase 3 goal: build the STOCK kernel unchanged (plus our touchscreen fix) and
# boot Android with it, to prove the source actually works before adding Halium.
#
# Usage:
#   scripts/build-kernel.sh              # build with chopin_user_defconfig
#   scripts/build-kernel.sh menuconfig   # open config editor
#   scripts/build-kernel.sh clean        # wipe the output dir
#
# Writes nothing to the phone. Output goes to build/kernel-out/.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Override with env vars to build another tree, e.g. the LineageOS one:
#   KSRC=kernel/lineage-mt6893 OUT=build/kernel-out-lineage DEFCONFIG="chopin_defconfig chopin-port.config" STOCK_PIN=0 scripts/build-kernel.sh
KSRC="$(realpath "${KSRC:-$ROOT/kernel/chopin-r-oss}")"
OUT="$(realpath -m "${OUT:-$ROOT/build/kernel-out}")"
DEFCONFIG="${DEFCONFIG:-chopin_user_defconfig}"
# STOCK_PIN=1: pin vermagic + GPU/TEE versions for Xiaomi chopin-r-oss. Off for trees that already set them.
STOCK_PIN="${STOCK_PIN:-1}"
CLANG="$ROOT/tools/toolchain/clang-r383902"
GCC="$ROOT/tools/toolchain/gcc-aarch64-4.9"

for d in "$KSRC" "$CLANG/bin" "$GCC/bin"; do
  [ -d "$d" ] || { echo "ERROR: missing $d"; exit 1; }
done
command -v bc >/dev/null || { echo "ERROR: bc not found in PATH"; exit 1; }

export PATH="$CLANG/bin:$GCC/bin:$PATH"
export ARCH=arm64
export SUBARCH=arm64
export CROSS_COMPILE=aarch64-linux-androidkernel-
export CLANG_TRIPLE=aarch64-linux-gnu-

# Keep the build reproducible and avoid a "-dirty" / random git hash suffix.
export KBUILD_BUILD_USER=builder
export KBUILD_BUILD_HOST=chopin
export LOCALVERSION=""

MAKE_ARGS=(
  -C "$KSRC"
  O="$OUT"
  ARCH=arm64
  CC=clang
  LD=ld.lld
  AR=llvm-ar
  NM=llvm-nm
  OBJCOPY=llvm-objcopy
  OBJDUMP=llvm-objdump
  STRIP=llvm-strip
  CROSS_COMPILE=aarch64-linux-androidkernel-
  CLANG_TRIPLE=aarch64-linux-gnu-
  HOSTCC=gcc
  HOSTCXX=g++
  # Arch's OpenSSL 3.x removed the ENGINE API that this 4.14-era host tool
  # (scripts/extract-cert.c) still calls, so it fails to link. OPENSSL_ENGINE_STUBS
  # is OpenSSL's own escape hatch and supplies the missing symbols.
  # Safe here: CONFIG_MODULE_SIG is off and CONFIG_SYSTEM_TRUSTED_KEYS is empty,
  # so the tool is built but never does anything. No kernel source is modified.
  HOSTCFLAGS="-DOPENSSL_ENGINE_STUBS -Wno-deprecated-declarations"
)

case "${1:-build}" in
  clean)
    rm -rf "$OUT"
    echo "cleaned $OUT"
    exit 0
    ;;
  menuconfig)
    mkdir -p "$OUT"
    make "${MAKE_ARGS[@]}" menuconfig
    exit 0
    ;;
esac

mkdir -p "$OUT"

echo "=== defconfig ==="
# DEFCONFIG may list config fragments after the defconfig, the way UBports deviceinfo does:
#   DEFCONFIG="chopin_defconfig chopin-port.config halium.config"
# shellcheck disable=SC2086
make "${MAKE_ARGS[@]}" $DEFCONFIG
if [ "$STOCK_PIN" = 1 ]; then

# Match the stock kernel's version string EXACTLY.
#
# Why this matters: every prebuilt module in /vendor/lib/modules (wifi, bt,
# gps, fpsgo, met...) embeds a "vermagic" string naming the kernel release it
# was built for, and CONFIG_MODULE_FORCE_LOAD is off, so a mismatch means none
# of them can load. Android loads these during boot.
#   stock : 4.14.186-g844fd19c60e0
#   ours  : 4.14.186-g2af31af37-dirty   (LOCALVERSION_AUTO appends our git hash)
# LOCALVERSION_AUTO must be off or setlocalversion re-appends our own hash.
STOCK_LOCALVERSION="${STOCK_LOCALVERSION:--g844fd19c60e0}"
echo "=== pinning kernel version to stock: 4.14.186${STOCK_LOCALVERSION} ==="
"$KSRC/scripts/config" --file "$OUT/.config" \
  --set-str LOCALVERSION "$STOCK_LOCALVERSION" \
  --disable LOCALVERSION_AUTO

# Match the stock kernel's driver versions (values from firmware/from-phone/running-kernel.config).
# chopin-r-oss only ships GPU r25p0 + TEE 300; the phone's 2024 firmware needs r32p1 + 400.
# Driver source copied from MiCode pissarro-s-oss (approved 2026-11-15, see RULES.md).
# PANIC_ON_OOPS: stock has it off; defconfig turns it on, which reboots on any small kernel error.
"$KSRC/scripts/config" --file "$OUT/.config" \
  --set-str MTK_GPU_VERSION "mali valhall r32p1" \
  --set-str MICROTRUST_TEE_VERSION "400" \
  --disable PANIC_ON_OOPS
make "${MAKE_ARGS[@]}" olddefconfig >/dev/null
grep -E '^CONFIG_LOCALVERSION' "$OUT/.config"
fi
# Extra scripts/config arguments, e.g. KCONFIG_ARGS="--disable COMPAT_VDSO"
if [ -n "${KCONFIG_ARGS:-}" ]; then
  # shellcheck disable=SC2086
  "$KSRC/scripts/config" --file "$OUT/.config" $KCONFIG_ARGS
  make "${MAKE_ARGS[@]}" olddefconfig >/dev/null
fi
grep -E '^CONFIG_(LOCALVERSION|MTK_GPU_VERSION|MICROTRUST_TEE_VERSION|PANIC_ON_OOPS)' "$OUT/.config" || true

# Build ONLY the kernel image, not dtbs.
#
# Why: Xiaomi did not publish MediaTek's customer DTS directory
# (arch/arm64/boot/dts/k6891v1_64/), so xiaomi-mt6891-common.dtsi fails on
# `#include <k6891v1_64/cust.dtsi>`. We do not need it: the stock boot.img is
# header v2, which carries the DTB in its own section (201848 bytes at
# 0x47c80000) rather than appended to the kernel. So we reuse the stock DTB
# verbatim and only replace the kernel.
TARGET="${TARGET:-Image.gz}"

echo "=== build $TARGET (-j$(nproc)) ==="
# Check make's own exit code. A failed build leaves the PREVIOUS Image.gz in place,
# so "the file exists" is not proof that this build worked.
set +o pipefail
make "${MAKE_ARGS[@]}" -j"$(nproc)" "$TARGET" 2>&1 | tee "$OUT/build.log" | \
  grep -E '^\s*(CC|LD|AR|GEN)\s' | tail -3
MAKE_RC=${PIPESTATUS[0]}
set -o pipefail
if [ "$MAKE_RC" -ne 0 ]; then
  echo "BUILD FAILED (make exit $MAKE_RC). Old Image.gz, if any, is stale. Errors:"
  grep -E 'error:|Error [0-9]' "$OUT/build.log" | tail -20
  exit 1
fi

echo
echo "=== result ==="
ls -la "$OUT/arch/arm64/boot/Image.gz" "$OUT/arch/arm64/boot/Image" 2>/dev/null || {
  echo "NO KERNEL IMAGE. Last errors:"
  grep -iE 'error|Error [0-9]' "$OUT/build.log" | tail -20
  exit 1
}
