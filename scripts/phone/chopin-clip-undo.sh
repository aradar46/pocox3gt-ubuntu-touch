#!/bin/sh
# Undo chopin-clip-install.sh: back to the qtmir plugin with only fix 0001, remove the pyclip stand-in.
# Run on the phone: sudo sh ~/chopin-clip/undo.sh   then reboot.
# (To go all the way back to the stock plugin: sudo sh ~/chopin-fix/undo.sh)
set -e
P=/usr/lib/aarch64-linux-gnu/qt5/qml/QtMir.0.1/Application/libqtmirapplicationplugin.so
mount -o remount,rw /
[ -e "$P.chopin-0001" ] && cp -a "$P.chopin-0001" "$P"
sync
mount -o remount,ro / || echo "note: / still busy, stays rw until reboot"
rm -f /home/phablet/.local/lib/python3.12/site-packages/pyclip.py
sha256sum "$P"
echo "Restored. Now reboot the phone."
