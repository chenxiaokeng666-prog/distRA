#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${SCRIPT_DIR}/out"

mkdir -p "${OUT_DIR}"

echo "[1/3] Building Debian bookworm-slim rootfs inside Podman..."
CID=$(podman create --rm=false docker.io/library/debian:bookworm-slim sleep 3600)
cleanup() {
    podman rm -f "${CID}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

podman start "${CID}" >/dev/null
podman exec "${CID}" bash -c '
    set -euo pipefail
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
        linux-image-amd64 \
        busybox-static \
        kmod \
        python3 \
        ca-certificates \
        xserver-xorg-core \
        xserver-xorg-input-libinput \
        xserver-xorg-video-fbdev \
        xserver-xorg-video-vesa \
        xinit \
        openbox \
        chromium \
        fonts-dejavu-core
    rm -rf /var/lib/apt/lists/*
'

echo "[2/3] Assembling initramfs with distRA core and /init..."
podman cp "${REPO_ROOT}/distra" "${CID}:/opt/distra_pkg"
podman cp "${SCRIPT_DIR}/init" "${CID}:/init"

podman exec "${CID}" bash -c '
    set -euo pipefail
    mkdir -p /opt/distra
    mv /opt/distra_pkg /opt/distra/distra
    chmod +x /init

    # Install busybox applets for minimal userland utilities
    /bin/busybox --install -s /bin

    # Extract vmlinuz and build compressed initramfs
    KVER=$(ls /lib/modules | head -n1)
    cp /boot/vmlinuz-${KVER} /tmp/vmlinuz

    # Strip unneeded docs/locales/manpages and heavy non-virtio kernel drivers
    # Keep virtio_net so QEMU user-mode networking + GUI/federation work!
    rm -rf /usr/share/doc/* /usr/share/man/* /usr/share/locale/* /var/cache/apt/* /boot/*
    find /lib/modules/${KVER}/kernel/drivers/net -mindepth 1 \
        ! -name 'virtio_net*' ! -name '*failover*' -exec rm -rf {} + 2>/dev/null || true
    find /lib/modules/${KVER}/kernel/drivers/gpu/drm -mindepth 1 \
        ! -name 'virtio*' ! -name 'qxl*' ! -name 'bochs*' ! -name 'tiny*' -exec rm -rf {} + 2>/dev/null || true
    rm -rf /lib/modules/${KVER}/kernel/drivers/sound \
           /lib/modules/${KVER}/kernel/drivers/media \
           /lib/modules/${KVER}/kernel/drivers/infiniband \
           /lib/modules/${KVER}/kernel/drivers/scsi \
           /lib/modules/${KVER}/kernel/drivers/usb \
           /lib/modules/${KVER}/kernel/drivers/bluetooth \
           /lib/modules/${KVER}/kernel/sound
    depmod "${KVER}" 2>/dev/null || true

    cd /
    find . -xdev \
        ! -path "./proc*" \
        ! -path "./sys*" \
        ! -path "./dev*" \
        ! -path "./tmp/vmlinuz" \
        ! -path "./tmp/initramfs.cpio.gz" \
        | cpio -o -H newc --quiet | gzip -1 > /tmp/initramfs.cpio.gz
'

echo "[3/3] Extracting vmlinuz and initramfs.cpio.gz to distro/out/..."
podman cp "${CID}:/tmp/vmlinuz" "${OUT_DIR}/vmlinuz"
podman cp "${CID}:/tmp/initramfs.cpio.gz" "${OUT_DIR}/initramfs.cpio.gz"

echo "Done!"
ls -lh "${OUT_DIR}/vmlinuz" "${OUT_DIR}/initramfs.cpio.gz"
