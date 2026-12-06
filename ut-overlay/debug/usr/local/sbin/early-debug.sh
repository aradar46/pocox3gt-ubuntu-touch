#!/bin/sh
# chopin port DEBUG ONLY: early USB RNDIS + root telnet shell, independent of usb-moded and Android.
# Lets us inspect a boot that stalls in systemd (`systemctl list-jobs`). REMOVE before any real use:
# it is an unauthenticated root shell on the USB cable.
# Same gadget recipe and IP as the Halium initramfs rescue shell (scripts/panic/telnet).
BB=/usr/local/sbin/busybox-dbg      # static busybox copied from the Halium initramfs (has telnetd)
IP=192.168.2.15
CFG=/sys/kernel/config
G=$CFG/usb_gadget/dbg
D=/dev/.early-debug                  # /dev survives systemd start; /run gets a new tmpfs
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ -e $D/telnetd.started ] && exit 0  # already started by early-debug-init (before systemd)
mkdir -p $D
exec >>$D/log 2>&1
set -x
grep -q " $CFG configfs" /proc/mounts || mount -t configfs none $CFG
if [ ! -d $G ]; then
    mkdir $G
    echo 0x18D1 > $G/idVendor
    echo 0xD002 > $G/idProduct
    mkdir $G/strings/0x409
    echo early-debug          > $G/strings/0x409/serialnumber
    echo "chopin early-debug" > $G/strings/0x409/manufacturer
    echo "systemd booting"    > $G/strings/0x409/product
    mkdir $G/functions/rndis.usb0
    mkdir -p $G/configs/c.1/strings/0x409
    echo rndis > $G/configs/c.1/strings/0x409/configuration
    ln -s $G/functions/rndis.usb0 $G/configs/c.1/
    ls /sys/class/udc | grep -v dummy | head -1 > $G/UDC
fi
sleep 1
IF=notfound
$BB ifconfig rndis0 $IP up && IF=rndis0
[ $IF = notfound ] && $BB ifconfig usb0 $IP up && IF=usb0
printf 'start 192.168.2.20\nend 192.168.2.90\nlease_file %s/leases\ninterface %s\noption subnet 255.255.255.0\n' $D $IF > $D/udhcpd.conf
touch $D/leases
$BB udhcpd $D/udhcpd.conf
touch $D/telnetd.started
exec $BB telnetd -F -b $IP:23 -l /bin/bash
