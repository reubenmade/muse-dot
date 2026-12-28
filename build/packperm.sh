#!/bin/sh
# alpine container (amd64): merge overlay into the built root for flash, no secrets, and make the UBIFS image.
set -e
apk add -q --no-cache mtd-utils-ubi 2>/dev/null || apk add -q --no-cache mtd-utils
rm -rf /out/root /out/system.img; cp -a /in/r /out/root; cd /out/root
rm -f etc/inittab; cp -r /overlay/. .
chown -R 0:0 usr/local lib/dotmods lib/dotfw opt etc/inittab etc/hostname etc/mdev.conf etc/recovery.prop etc/asound.conf etc/shairport-sync.conf etc/avahi etc/musegadget
rm -f etc/avahi/services/*.service etc/asound.conf
rm -rf usr/share/X11 usr/share/sounds usr/share/fonts usr/share/fontconfig usr/share/man usr/share/doc usr/share/alsa/ucm2 usr/share/gir-1.0
rm -rf usr/lib/python3.14/ensurepip usr/lib/python3.14/idlelib usr/lib/python3.14/turtledemo usr/lib/python3.14/tkinter usr/lib/python3.14/pydoc_data
rm -rf lib/firmware etc/firmware vendor system var/log var/tmp run tmp var/run
mkdir -p lib etc vendor system/vendor system/bin run var/log dev proc sys data var/lib/dot home/muse; mkdir -m 1777 tmp; ln -s /run var/run; ln -s /tmp var/tmp
mkdir -p -m 700 root/.ssh var/lib/musegadget; chmod 700 root root/.ssh var/lib/musegadget
for l in lib/firmware etc/firmware vendor/firmware system/vendor/firmware; do ln -s /lib/dotfw $l; done
/lib/ld-musl-x86_64.so.1 /bin/busybox --list-full | while read -r p; do [ -e "$p" ] || [ -L "$p" ] || { mkdir -p "$(dirname "$p")"; ln -s /bin/busybox "$p"; }; done
ln -sf /bin/busybox system/bin/sh; ln -sf /bin/busybox sbin/sh; ln -sf /bin/busybox sbin/init; ln -sf /usr/local/sbin/getprop sbin/getprop
[ -L etc/ssl/cert.pem ] || ln -sf certs/ca-certificates.crt etc/ssl/cert.pem
u() { sed -i "/^$1:/d" etc/passwd etc/group; echo "$1:x:$2:$2:$1:$3:$4" >> etc/passwd; echo "$1:x:$2:" >> etc/group; }
u messagebus 100 /run/dbus /sbin/nologin; u avahi 101 /run/avahi-daemon /sbin/nologin; u shairport 102 /var/empty /sbin/nologin; u muse 1000 /home/muse /bin/sh
sed -i '/^inet:/d' etc/group; echo 'inet:x:3003:root,avahi,shairport,muse' >> etc/group
sed -i '/^\(messagebus\|avahi\|shairport\|muse\):/d' etc/shadow; for n in messagebus avahi shairport muse; do echo "$n:!::0:::::" >> etc/shadow; done
sed -i 's/^root:[^:]*:/root:*:/' etc/shadow; sed -i 's#^root:.*#root:x:0:0:root:/root:/bin/sh#' etc/passwd
chown 1000:1000 home/muse; h=usr/lib/dbus-1.0/dbus-daemon-launch-helper; [ -e usr/libexec/dbus-daemon-launch-helper ] && h=usr/libexec/dbus-daemon-launch-helper; [ -e $h ] && chown 0:100 $h && chmod 4750 $h
sed -i 's/^# *ExchangeMTU *=.*/ExchangeMTU = 256/' etc/bluetooth/main.conf
cp /key.pub root/.ssh/authorized_keys; chown -R 0:0 root; chmod 600 root/.ssh/authorized_keys; echo /bin/sh > etc/shells
echo 'muse-dot 1' > etc/dot-release; printf 'Muse Dot\n' > etc/motd
rm -f etc/machine-id var/lib/dbus/machine-id
grep -rlE 'mgst_[A-Za-z0-9]|psk=' . 2>/dev/null | grep -v '^./usr/lib\|^./opt/muse/musegadget' || echo "no secrets found"
du -sm .; find . | wc -l
mkfs.ubifs -r /out/root -m 4096 -e 253952 -c 538 -x zlib -F -o /out/system.img
ls -la /out/system.img; chown 1001 /out/system.img
