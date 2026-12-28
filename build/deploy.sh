#!/bin/sh
# Copy our changed programs to the installed Dot over Wi-Fi and restart them. Old copies stay in /var/lib/dot/old.
set -e
cd /srv/claude/ops/echo/build/overlay; K=/srv/claude/ops/echo/private
F="opt/muse/dot_voice.py usr/local/sbin/dot-panel usr/local/sbin/dot-pcm usr/local/sbin/dot-svc usr/local/sbin/dot-voice usr/local/bin/dot-tool usr/local/bin/dot-airvol etc/shairport-sync.conf usr/local/lib/dot/dotcue.py usr/local/lib/dot/muselook.py usr/local/lib/dot/dottap.py etc/musegadget opt/muse/musegadget/data/guide.md"
R="ssh -i $K/dot_ssh -o UserKnownHostsFile=$K/known_hosts -o ConnectTimeout=6 -o HostKeyAlias=muse-dot root@${DOT:-muse-dot.local}"
tar -c --owner=0 --group=0 -f - $F | $R 'set -e; umask 022; rm -rf /tmp/new; mkdir -p /tmp/new /var/lib/dot/old; tar -xf - -C /tmp/new; cd /tmp/new
python3 -m py_compile usr/local/sbin/dot-panel usr/local/lib/dot/dotcue.py usr/local/lib/dot/muselook.py usr/local/lib/dot/dottap.py opt/muse/dot_voice.py; find . -name __pycache__ -prune -exec rm -rf {} \;
cd /; for f in $(cd /tmp/new; find . -type f); do [ -f "$f" ] && [ ! -e "/var/lib/dot/old/$f" ] && { mkdir -p "/var/lib/dot/old/$(dirname $f)"; cp -p "$f" "/var/lib/dot/old/$f"; }; mkdir -p "$(dirname $f)"; cp -p "/tmp/new/$f" "$f.new"; mv -f "$f.new" "$f"; done
chown -R 0:0 etc/musegadget usr/local/lib/dot; sync; rm -rf /tmp/new; echo copied'
# The speaker tuning is made from this Dot's own backup (mktuning.py). Without it music plays plain.
[ ! -s $K/tuning/tuning.bin ] || $R 'umask 077; cat > /var/lib/dot/tuning.bin.new && mv /var/lib/dot/tuning.bin.new /var/lib/dot/tuning.bin' < $K/tuning/tuning.bin
$R 'for p in "[d]ot-pcm mix" "sbin/[d]ot-panel" "[m]usegadget run" "[d]ot_voice voice-call" "^[s]hairport-sync"; do pkill -f "$p"; done; echo restarted'
