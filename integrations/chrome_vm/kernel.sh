#!/bin/sh
# Extract only the kernel and build configuration. Never install a boot loader,
# run kernel maintainer scripts, or package a second initramfs or module tree.
set -eu
export LC_ALL=C
mkdir -p /vm
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
chown _apt "$scratch"
cd "$scratch"
apt-get download linux-image-cloud-amd64
image=$(dpkg-deb -f ./*.deb Depends | awk '{ print $1 }')
case "$image" in
    linux-image-[0-9]*-cloud-amd64) ;;
    *) echo "Unexpected Debian cloud kernel dependency" >&2; exit 1 ;;
esac
rm ./*.deb
apt-get download "$image"
dpkg-deb --fsys-tarfile ./*.deb | tar -xf - --wildcards './boot/vmlinuz-*' './boot/config-*'
for feature in BLK_DEV_INITRD BINFMT_SCRIPT DEVTMPFS SERIAL_8250_CONSOLE PROC_FS SYSFS \
               TMPFS USER_NS PID_NS NET_NS SECCOMP SECCOMP_FILTER; do
    grep -qx "CONFIG_${feature}=y" boot/config-* || {
        echo "Kernel is missing built-in $feature" >&2
        exit 1
    }
done
install -m 0644 boot/vmlinuz-* /vm/kernel
test -s /vm/kernel
