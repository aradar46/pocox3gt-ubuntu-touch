#!/bin/sh
# Run on the phone: sudo sh ~/chopin-clip/install.sh   then reboot.
# Clipboard sharing Ubuntu Touch <-> Waydroid:
#  1) qtmir Application plugin = 0001 (Waydroid windows) + 0002 (DBusFocusInfo accepts the Waydroid clipboard id
#     while Waydroid is focused). The plugin installed now (0001 only) is kept as *.chopin-0001.
#  2) pyclip stand-in in phablet's user site-packages, so Waydroid starts its clipboard bridge.
# Undo: sudo sh ~/chopin-clip/undo.sh  then reboot.
set -e
D=/home/phablet/chopin-clip
P=/usr/lib/aarch64-linux-gnu/qt5/qml/QtMir.0.1/Application/libqtmirapplicationplugin.so
S=/home/phablet/.local/lib/python3.12/site-packages
(cd "$D" && sha256sum -c SHA256SUMS)
mount -o remount,rw /
[ -e "$P.chopin-original" ] || cp -a "$P" "$P.chopin-original"
[ -e "$P.chopin-0001" ] || cp -a "$P" "$P.chopin-0001"
install -m 644 -o root -g root "$D/libqtmirapplicationplugin.so" "$P"
sync
mount -o remount,ro / || echo "note: / still busy, stays rw until reboot"
install -d -o phablet -g phablet "$S"
install -m 644 -o phablet -g phablet "$D/pyclip.py" "$S/pyclip.py"
sha256sum "$P" "$S/pyclip.py"
echo "Installed. Now reboot the phone."
