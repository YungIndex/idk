#!/usr/bin/env bash
# Build the Vela installer ISO. Needs Linux with podman, root, and about 40 GB free.
# Usage: sudo ./build-iso.sh [image-ref]
#   Pass a registry ref (e.g. ghcr.io/you/vela:45) to push the image, so that the
#   installed system can receive updates from it.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

FEDORA_RELEASE="${FEDORA_RELEASE:-45}"
IMAGE="${1:-localhost/vela:${FEDORA_RELEASE}}"
BUILDER="quay.io/centos-bootc/bootc-image-builder:latest"

[[ $EUID -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }
command -v podman >/dev/null || { echo "Install podman first." >&2; exit 1; }
free_gb=$(df --output=avail -BG . | tail -1 | tr -dc '0-9')
(( free_gb >= 30 )) || { echo "Only ${free_gb} GB free here; need at least 30." >&2; exit 1; }

podman build --pull=newer --build-arg "FEDORA_RELEASE=${FEDORA_RELEASE}" \
  -t "$IMAGE" -f image/Containerfile image
podman run --rm "$IMAGE" /usr/bin/vela-audit
[[ $IMAGE == localhost/* ]] || podman push "$IMAGE"

mkdir -p output
podman run --rm --privileged --pull=newer \
  --security-opt label=type:unconfined_t \
  -v "$PWD/installer/config.toml:/config.toml:ro" \
  -v "$PWD/output:/output" \
  -v /var/lib/containers/storage:/var/lib/containers/storage \
  "$BUILDER" --type anaconda-iso --rootfs btrfs --use-librepo=false "$IMAGE"

mv -f output/bootiso/install.iso "output/vela-${FEDORA_RELEASE}-x86_64.iso"
(cd output && sha256sum "vela-${FEDORA_RELEASE}-x86_64.iso" | tee SHA256SUMS)
