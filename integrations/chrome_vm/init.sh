#!/bin/busybox sh
# PID 1. Only the protocol stream goes to ttyS0. Do not start a shell on failure.
set -eu
export PATH=/usr/bin:/bin
bb=/bin/busybox
shutdown() {
    "$bb" sleep 1
    "$bb" poweroff -f
}
trap shutdown EXIT
"$bb" mount -t devtmpfs -o nosuid devtmpfs /dev
exec </dev/ttyS0 >/dev/ttyS0 2>/dev/null
"$bb" stty 115200 raw -echo clocal
"$bb" mount -t proc -o nosuid,nodev,noexec proc /proc
"$bb" mount -t sysfs -o ro,nosuid,nodev,noexec sysfs /sys
"$bb" mount -t tmpfs -o nosuid,nodev,mode=1777,size=480m tmpfs /tmp
"$bb" mkdir -p /dev/shm /dev/pts
"$bb" mount -t tmpfs -o nosuid,nodev,mode=1777,size=128m tmpfs /dev/shm
"$bb" mount -t devpts -o nosuid,noexec,mode=0620 devpts /dev/pts

umask 077
export HOME=/tmp/home XDG_RUNTIME_DIR=/tmp/runtime TMPDIR=/tmp LANG=C.UTF-8
export PYTHONPATH=/work
"$bb" mkdir -m 0700 "$HOME" "$XDG_RUNTIME_DIR"
"$bb" chown 10001:10001 "$HOME" "$XDG_RUNTIME_DIR"
cd /work
if ! /usr/bin/setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs \
    /usr/bin/python3 -B -u /work/integrations/chrome_vm/guest.py 2>/tmp/guest.log; then
    # Only the static probe may emit diagnostic lines. Real responses stay private.
    if "$bb" grep -qw 'distil.probe=1' /proc/cmdline; then
        "$bb" head -n 14 /tmp/guest.log
        "$bb" tail -n 10 /tmp/guest.log
    fi
    exit 1
fi
