set -e
apk add -q --no-cache cpio
cp -a /rec /w; cp /perm/init /w/init; chmod 755 /w/init; chown -R 0:0 /w; rm -f /w/dev/console /w/dev/null; mknod -m 600 /w/dev/console c 5 1; mknod -m 666 /w/dev/null c 1 3
cd /w; find . | sort | cpio -o -H newc 2>/dev/null | gzip -9n > /perm/ramdisk.cpio.gz; chown 1001:1001 /perm/ramdisk.cpio.gz; ls -la /perm/ramdisk.cpio.gz
