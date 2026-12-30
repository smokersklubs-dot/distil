#!/bin/sh
# Limit the archive to the offline browser worker. Never recurse into /vm,
# the surrounding tools filesystem, Docker's bind files or the build context.
set -eu
export LC_ALL=C
umask 022
base=$PWD/root
test -f "$base/work/integrations/chrome_vm/guest.py"
# Only the emulated guest gets a longer DevTools transport budget. Fail
# closed if the pinned implementation changes. No check or prompt is edited.
browser="$base/work/scripts/business_artifacts.py"
test "$(grep -Fc 'deadline=time.monotonic()+45' "$browser")" = 1
sed -i 's/deadline=time.monotonic()+45$/deadline=time.monotonic()+180/' "$browser"
grep -qF 'deadline=time.monotonic()+180' "$browser"
sha256sum /work/scripts/business_artifacts.py "$browser"
test -x /usr/lib/chromium/chromium
test -u /usr/lib/chromium/chrome-sandbox
test -x /usr/bin/python3
test -x /usr/bin/setpriv
find "$base/work" -type d -name __pycache__ -prune -exec rm -rf '{}' +
test -z "$(find "$base/work" -type l -print -quit)"
mkdir -p "$base"/usr/bin "$base"/usr/lib "$base"/usr/lib64 "$base"/usr/share "$base"/etc \
    "$base"/dev "$base"/proc "$base"/sys "$base"/tmp "$base"/run "$base"/var/cache
ln -s usr/bin "$base/bin"
ln -s usr/lib "$base/lib"
ln -s usr/lib64 "$base/lib64"
install -m 0755 init.sh "$base/init"
install -m 0755 /bin/busybox "$base/usr/bin/busybox"
ln -s busybox "$base/usr/bin/sh"
install -m 0755 /usr/bin/setpriv "$base/usr/bin/setpriv"
install -m 0755 /usr/bin/python3 "$base/usr/bin/python3"
stdlib=$(/usr/bin/python3 -B -c 'import sysconfig;print(sysconfig.get_path("stdlib"))')
case "$stdlib" in /usr/lib/python3.*) ;; *) exit 1 ;; esac
cp -a "$stdlib" /usr/lib/chromium "$base/usr/lib/"
# The official binary locates its resources and setuid helper beside itself.
# Leave the sandbox intact. Avoid sourcing any host-specific launcher settings.
ln -s ../lib/chromium/chromium "$base/usr/bin/chromium"

# Include the ELF interpreter, linked libraries, and modules opened dynamically.
# ldd is run only on trusted, installed Debian binaries, never on project files.
for executable in /usr/bin/python3 /usr/bin/setpriv /usr/lib/chromium/chromium \
    /usr/lib/chromium/chrome_crashpad_handler /usr/lib/chromium/chrome-sandbox \
    /usr/lib/chromium/*.so "$stdlib"/lib-dynload/*.so; do
    test -f "$executable" || continue
    ldd "$executable" > probe.txt 2>&1 || grep -Eq 'not a dynamic executable|statically linked' probe.txt
    cat probe.txt >> linked.txt
done
if grep -q 'not found' linked.txt; then
    echo "Missing shared library in Debian tools image" >&2
    exit 1
fi
awk '$2=="=>" && $3~/^\// {print $3} $1~/^\// {print $1}' linked.txt | sort -u > libraries.txt
for lib in /usr/lib/x86_64-linux-gnu/libnss*.so* /usr/lib/x86_64-linux-gnu/libsoftokn*.so* \
    /usr/lib/x86_64-linux-gnu/libfreebl*.so* /usr/lib/x86_64-linux-gnu/libsqlite3.so.0 \
    /usr/lib/x86_64-linux-gnu/libnspr4.so /usr/lib/x86_64-linux-gnu/libdrm.so.2; do
    test ! -f "$lib" || echo "$lib" >> libraries.txt
done
while read -r lib; do
    test -e "$base$lib" || install -D -m 0755 "$lib" "$base$lib"
done < libraries.txt
for item in /etc/fonts /usr/share/fonts /usr/share/fontconfig /var/cache/fontconfig \
            /usr/share/glib-2.0/schemas /usr/share/mime /usr/share/X11/xkb \
            /usr/lib/x86_64-linux-gnu/gconv /usr/lib/locale/C.utf8 /etc/ld.so.cache; do
    if test -e "$item"; then
        mkdir -p "$base$(dirname "$item")"
        cp -a "$item" "$base$item"
    fi
done
printf 'root:x:0:0:root:/root:/bin/sh\nworker:x:10001:10001:worker:/tmp/home:/bin/sh\nnobody:x:65534:65534:nobody:/:/bin/false\n' > "$base/etc/passwd"
printf 'root:x:0:\nworker:x:10001:\nnogroup:x:65534:\n' > "$base/etc/group"
printf 'passwd: files\ngroup: files\nhosts: files\n' > "$base/etc/nsswitch.conf"
printf '127.0.0.1 localhost\n' > "$base/etc/hosts"
find "$base" -type d -name __pycache__ -prune -exec rm -rf '{}' +
# No chroot or extra build capabilities are required.
test -x "$base/lib64/ld-linux-x86-64.so.2"
test -u "$base/usr/lib/chromium/chrome-sandbox"
test -n "$(find "$base/usr/share/fonts" -type f -print -quit)"
cd "$base"
find . -print0 | sort -z | cpio --null -o -H newc --owner=0:0 --reproducible > /vm/root.cpio
test -s /vm/root.cpio
chmod 0644 /vm/root.cpio
du -h /vm/kernel /vm/root.cpio
cd ..
rm -rf "$base"
