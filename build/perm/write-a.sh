#!/bin/sh
# Runs ON the Dot (RAM rescue). Writes the UBIFS image to system_a with ubiupdatevol.
# crumpet-ubi only accepts SquashFS for system_*, so its other checks are repeated here.
set -eu
I=/tmp/system.img; H=$1; S=$2
[ "$(crumpet-active-slot.sh)" = b ] || { echo "slot B not active"; exit 1; }
D=$(readlink -f /dev/crumpet/ubi/system_a); N=${D##*/}; Y=/sys/class/ubi/$N
[ "$(cat $Y/name)" = system_a ] || { echo "wrong volume"; exit 1; }
if grep -E "^($D|ubi[0-9]*[:_](system_a|0)|/dev/block/ubiblock${N#ubi}) " /proc/mounts; then echo "in use"; exit 1; fi
[ "$(wc -c < $I)" = "$S" ] && [ "$S" -le $(( $(cat $Y/reserved_ebs) * $(cat $Y/usable_eb_size) )) ] || { echo "bad size"; exit 1; }
h=$(sha256sum $I); [ "${h%% *}" = "$H" ] || { echo "bad hash"; exit 1; }
ubiupdatevol $D $I
sync
r=$(head -c $S $D | sha256sum); [ "${r%% *}" = "$H" ] || { echo "READBACK DIFFERS"; exit 1; }
[ "$(cat $Y/upd_marker)$(cat $Y/corrupted)" = 00 ] || { echo "volume flagged"; exit 1; }
rm $I
echo SYSTEM_A_WRITTEN
