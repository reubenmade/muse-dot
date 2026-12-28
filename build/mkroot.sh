#!/bin/sh
# runs inside alpine:3.24 (amd64); builds an armv7 root in /out/r
set -e
rm -rf /out/r; mkdir -p /out/r
apk --root /out/r --arch armv7 --initdb --no-scripts --no-cache --keys-dir /usr/share/apk/keys/armv7 \
  -X https://dl-cdn.alpinelinux.org/alpine/v3.24/main -X https://dl-cdn.alpinelinux.org/alpine/v3.24/community \
  add alpine-baselayout busybox busybox-binsh musl-utils ca-certificates-bundle \
  python3 py3-cryptography py3-websockets py3-dbus py3-gobject3 py3-cffi opus \
  bluez bluez-deprecated bluez-btmgmt dbus wpa_supplicant alsa-utils i2c-tools evtest dropbear libstdc++ shairport-sync avahi 2>&1 | tail -60
du -sm /out/r
