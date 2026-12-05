#!/usr/bin/env bash
set -euo pipefail

# Build a self-contained bootable ISO (distra-os.iso) + QCOW2 for GNOME Boxes (Fedora Kutular)
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${ROOT_DIR}/distro/out"
mkdir -p "${OUT_DIR}"

if [[ "${1:-}" == "--rebuild" || ! -f "${OUT_DIR}/vmlinuz" || ! -f "${OUT_DIR}/initramfs.cpio.gz" ]]; then
  bash "${ROOT_DIR}/distro/build_image.sh"
fi

if [ ! -f "${OUT_DIR}/arazi.img" ]; then
  qemu-img create -f raw "${OUT_DIR}/arazi.img" 128M >/dev/null
  mkfs.ext4 -q -F -L DISTRA_ARAZI "${OUT_DIR}/arazi.img"
fi

if command -v qemu-img >/dev/null 2>&1; then
  qemu-img convert -f raw -O qcow2 "${OUT_DIR}/arazi.img" "${OUT_DIR}/distra-fedora-box.qcow2"
fi

echo "[Boxes ISO] Building bootable GRUB2 ISO (distro/out/distra-os.iso)..."
CID=$(podman create --rm=false docker.io/library/debian:bookworm-slim sleep 3600)
cleanup_iso() {
  podman rm -f "${CID}" >/dev/null 2>&1 || true
}
trap cleanup_iso EXIT

podman start "${CID}" >/dev/null
podman exec "${CID}" bash -c '
  set -euo pipefail
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends grub-pc-bin xorriso mtools
  mkdir -p /iso/boot/grub
'
podman cp "${OUT_DIR}/vmlinuz" "${CID}:/iso/boot/vmlinuz"
podman cp "${OUT_DIR}/initramfs.cpio.gz" "${CID}:/iso/boot/initramfs.cpio.gz"
podman exec "${CID}" bash -c '
  set -euo pipefail
  cat <<GRUB > /iso/boot/grub/grub.cfg
set timeout=1
set default=0
menuentry "distRA Spatial OS (Live + GUI 8484)" {
    linux /boot/vmlinuz console=ttyS0 console=tty0 root=/dev/ram0 rdinit=/init nomodeset
    initrd /boot/initramfs.cpio.gz
}
GRUB
  grub-mkrescue -o /tmp/distra-os.iso /iso 2>/dev/null
'
podman cp "${CID}:/tmp/distra-os.iso" "${OUT_DIR}/distra-os.iso"

echo "=== GNOME Boxes / Fedora Kutular Hazır ==="
ls -lh "${OUT_DIR}/distra-os.iso" "${OUT_DIR}/distra-fedora-box.qcow2"
