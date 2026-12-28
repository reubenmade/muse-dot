#!/bin/sh
# Stage 1, continued from the running RAM rescue. Boot images and slot choice are not touched.
set -e
E=/srv/claude/ops/echo; P=$E/build/perm; A="adb -s 0123456789ABCDEF"
H=6460f55efa43019a57a8b371436a6f6b520b883ce23dfd9473b57fb88730c739
$A push $P/write-a.sh /tmp/write-a.sh > /dev/null
$A shell "sh /tmp/write-a.sh $H 45203456" 2>&1 | tee $P/flash.log
grep -q SYSTEM_A_WRITTEN $P/flash.log || exit 1
$A shell 'mkdir -p /mnt && mount -t ubifs -o noatime,compr=zlib $(readlink -f /dev/crumpet/ubi/system_a) /mnt && cat /mnt/etc/dot-release && grep /mnt /proc/mounts && echo MOUNTED' | tee -a $P/flash.log
grep -q MOUNTED $P/flash.log || exit 1
$A push $E/nand-backups/device/dot-wifi.conf /mnt/etc/dot-wifi.conf > /dev/null
for f in identity.json pairing.json sdk_token; do $A push $E/private/state/$f /mnt/var/lib/musegadget/$f > /dev/null; done
$A shell "chown 0:0 /mnt/etc/dot-wifi.conf /mnt/var/lib/musegadget/*; chmod 600 /mnt/etc/dot-wifi.conf /mnt/var/lib/musegadget/*; ls -ln /mnt/var/lib/musegadget /mnt/etc/dot-wifi.conf; df -h /mnt; sync; umount /mnt && echo SECRETS_ADDED" | tee -a $P/flash.log
grep -q SECRETS_ADDED $P/flash.log || exit 1
