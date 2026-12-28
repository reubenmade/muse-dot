#!/bin/sh
# Runs ON the Dot, in the trial Alpine system. "check" is read-only; "write" flashes boot_a; "activate" makes slot A the default.
set -eu
C=/tmp/cr; export CRUMPET_STORAGE_ROOT=$C; T=$C/sbin; IMG=/tmp/boot_a.bin
H=e64ff5027d9cc1cf5bda25426cbd53877509eee153e0a176f3291dc32346993c; S=15990784
chmod 755 $T/*; ln -sfn /dev $C/dev; ln -sfn /sys $C/sys
mkdir -p /dev/mtd /dev/crumpet/mtd
for s in /sys/class/mtd/mtd*; do
	b=${s##*/}; case $b in *ro) continue ;; esac
	[ -c /dev/mtd/$b ] || mknod -m 600 /dev/mtd/$b c $(tr : ' ' < $s/dev)
	ln -sfn /dev/mtd/$b /dev/crumpet/mtd/$(cat $s/name)
done
[ "$(cat /sys/class/mtd/mtd9/name)" = misc ] && [ "$(cat /sys/class/mtd/mtd13/name)" = boot_a ] || { echo "partition layout differs"; exit 1; }
grep -q '^/dev/ubi1_0 / ubifs' /proc/mounts && [ "$(cat /sys/class/ubi/ubi1_0/name)" = system_a ] || { echo "not running from system_a"; exit 1; }
echo "active: $($T/crumpet-active-slot.sh)"; $T/crumpet-rollback-mtd bcb-status /dev/mtd/mtd9
case $1 in
check) ;;
write)
	[ "$($T/crumpet-active-slot.sh)" = b ] || { echo "slot B not active"; exit 1; }
	h=$(sha256sum $IMG); [ "${h%% *}" = $H ] && [ "$(wc -c < $IMG)" = $S ] || { echo "bad image"; exit 1; }
	$T/crumpet-flash.sh boot_a $IMG --raw && rm $IMG && echo BOOT_A_WRITTEN ;;
activate)
	$T/crumpet-rollback-mtd bcb-activate /dev/mtd/mtd9 a
	$T/crumpet-rollback-mtd bcb-success /dev/mtd/mtd9 a
	$T/crumpet-rollback-mtd bcb-success /dev/mtd/mtd9 b
	$T/crumpet-rollback-mtd bcb-status /dev/mtd/mtd9
	[ "$($T/crumpet-active-slot.sh)" = a ] && sync && echo SLOT_A_ACTIVE ;;
esac
