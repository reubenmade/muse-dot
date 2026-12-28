set -e
apk add -q --no-cache clang lld llvm
R=https://dl-cdn.alpinelinux.org/alpine/v3.24
apk --root /s --arch armv7 --initdb --no-scripts --no-cache --keys-dir /usr/share/apk/keys/armv7 -X $R/main add -q musl-dev gcc alsa-lib-dev
clang --target=armv7-alpine-linux-musleabihf --sysroot=/s -march=armv7-a -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -ffast-math -fno-finite-math-only -Wall -Wextra -fuse-ld=lld /d/dot-pcm.c -o /d/dot-pcm -lasound -lm
clang --target=armv7-alpine-linux-musleabihf --sysroot=/s -march=armv7-a -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -ffast-math -fno-finite-math-only -Wno-unused-function -fuse-ld=lld -I/d /t/tunetest.c -o /d/tunetest -lm
llvm-strip /d/dot-pcm /d/tunetest; chown 1001:1001 /d/tunetest; chown 1001:1001 /d/dot-pcm
