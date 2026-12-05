#!/usr/bin/env bash
set -euo pipefail

# Build a GNOME Boxes (Fedora Kutular) compatible QCOW2 disk image + launch helper
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${ROOT_DIR}/distro/out"
mkdir -p "${OUT_DIR}"

if [ ! -f "${OUT_DIR}/arazi.img" ]; then
  echo "Building base distro/out/arazi.img first..."
  bash "${ROOT_DIR}/distro/build_image.sh"
fi

if command -v qemu-img >/dev/null 2>&1; then
  qemu-img convert -f raw -O qcow2 "${OUT_DIR}/arazi.img" "${OUT_DIR}/distra-fedora-box.qcow2"
  echo "Created GNOME Boxes QCOW2 image: ${OUT_DIR}/distra-fedora-box.qcow2"
else
  echo "qemu-img not found; install qemu-img to convert arazi.img to qcow2."
fi

cat <<'EOF'
=== Fedora'da Çalıştırma (GNOME Kutular / Boxes & Podman) ===
1) Konteyner (Podman / Distrobox):
   podman build -t distra-os -f distro/Containerfile .
   podman run -d --name distra -p 8484:8484 distra-os
   Tarayıcı: http://127.0.0.1:8484

2) Sanal Makine (QEMU/KVM & GNOME Kutular):
   ./distro/run_qemu.sh
   veya GNOME Kutular'da 'distro/out/distra-fedora-box.qcow2' diskini içe aktarın.
EOF
