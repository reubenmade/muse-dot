#!/bin/sh
# x86 alpine container: cross-build the wake library for armv7 musl with clang + a signed armv7 sysroot.
set -e
apk add -q --no-cache bash clang lld llvm curl python3 coreutils tar grep sed
R=https://dl-cdn.alpinelinux.org/alpine/v3.24
apk --root /s --arch armv7 --initdb --no-scripts --no-cache --keys-dir /usr/share/apk/keys/armv7 -X $R/main add -q musl-dev g++ libstdc++-dev
F="--target=armv7-alpine-linux-musleabihf --sysroot=/s -march=armv7-a -mfpu=neon-vfpv4 -mfloat-abi=hard"
printf '#!/bin/sh\nexec clang %s -fuse-ld=lld -Wno-unused-command-line-argument "$@"\n' "$F" > /usr/local/bin/xcc
printf '#!/bin/sh\nexec clang++ %s -fuse-ld=lld -Wno-unused-command-line-argument "$@"\n' "$F" > /usr/local/bin/xcxx
chmod 755 /usr/local/bin/xc*
cp -r /src /w; cd /w/linux/wakeword
CC=xcc CXX=xcxx STRIP=llvm-strip bash build.sh "$@"
cp build/libmuse_wakeword.so build/ww-run /out/; chown 1001:1001 /out/*
