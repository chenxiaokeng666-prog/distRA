#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${SCRIPT_DIR}/out"
DISK_IMG="${OUT_DIR}/arazi.img"

if [[ ! -f "${OUT_DIR}/vmlinuz" || ! -f "${OUT_DIR}/initramfs.cpio.gz" ]]; then
    echo "Image not found in ${OUT_DIR}. Run ./distro/build_image.sh first." >&2
    exit 1
fi

if [[ ! -f "${DISK_IMG}" ]]; then
    echo "Creating persistent Arazi disk (${DISK_IMG}, 128M ext4)..."
    qemu-img create -f raw "${DISK_IMG}" 128M >/dev/null
    mkfs.ext4 -q -F -L DISTRA_ARAZI "${DISK_IMG}"
fi

KVM_ARGS=()
if [[ -w /dev/kvm ]]; then
    KVM_ARGS=(-enable-kvm -cpu host)
fi

exec qemu-system-x86_64 \
    "${KVM_ARGS[@]}" \
    -m 1024M \
    -kernel "${OUT_DIR}/vmlinuz" \
    -initrd "${OUT_DIR}/initramfs.cpio.gz" \
    -drive "file=${DISK_IMG},if=virtio,format=raw" \
    -append "console=ttyS0 root=/dev/ram0 rdinit=/init quiet" \
    -nographic
