Fallback path (superseded by the LineageOS kernel, see plan/PLAN.md).
Applies on top of MiCode chopin-r-oss 2af31af37 + patches/0001:
  1. copy drivers/misc/mediatek/gpu/gpu_mali/mali_valhall/mali-r32p1 and drivers/misc/mediatek/teei/400
     unmodified from MiCode pissarro-s-oss 206a568fc4c1
  2. apply 0001-mali-r32p1-*.patch
  3. build with scripts/build-kernel.sh (STOCK_PIN=1 sets GPU r32p1, TEE 400, PANIC_ON_OOPS off)
Builds clean. Never flashed. Still lacks the _ares charger/battery/typec drivers stock uses.
