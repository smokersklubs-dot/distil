# Build from the repository root with --build-arg TOOLS=<local Debian tools image>.
# The kernel and userspace are Debian amd64. No host devices or host mounts are needed.
ARG TOOLS
FROM ${TOOLS}
USER 0:0
WORKDIR /tmp/distil-vm-build
COPY integrations/chrome_vm/kernel.sh ./
RUN set -eu; \
    test "$(dpkg --print-architecture)" = amd64; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        busybox-static cpio util-linux qemu-system-x86 seabios; \
    sh kernel.sh; \
    qemu-system-x86_64 -accel help | grep -qw tcg; \
    rm -rf /var/lib/apt/lists/*

# Only the fixed evaluation sources and their data enter the guest filesystem.
# Do not COPY the repository root, results, model files or client configuration.
COPY scripts/ /work/scripts/
COPY distil_engine/ /work/distil_engine/
COPY docs/ /work/docs/
COPY fiches/ /work/fiches/
COPY evaluations/ /work/evaluations/
COPY qualification/ /work/qualification/
COPY revisions/ /work/revisions/
COPY candidates/ /work/candidates/
COPY integrations/ /work/integrations/
COPY integrations/chrome_vm/init.sh integrations/chrome_vm/pack.sh ./
RUN set -eu; \
    mkdir -p root/work/integrations/chrome_vm; \
    cp -a /work/scripts /work/distil_engine /work/docs /work/fiches /work/evaluations \
        /work/qualification /work/revisions /work/candidates root/work/; \
    cp /work/integrations/chrome_vm/guest.py root/work/integrations/chrome_vm/; \
    sh pack.sh
WORKDIR /work
USER 10001:10001
