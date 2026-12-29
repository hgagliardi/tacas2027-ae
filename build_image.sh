#!/usr/bin/env bash
# Builds the Docker image of the artifact.
#
#   ./build_image.sh            build for this machine's architecture and load it
#                               into the local Docker as tacas27-gr1:1.0
#   ./build_image.sh --export   [author] build linux/amd64 and linux/arm64 and write
#                               image/tacas27-gr1-{amd64,arm64}.tar.gz (for Zenodo)
#
# --export needs buildx with QEMU emulation for the foreign architecture, once:
#   docker run --privileged --rm tonistiigi/binfmt --install all
set -euo pipefail
cd "$(dirname "$0")"

IMAGE="tacas27-gr1:1.0"

if [ ! -f artifact/jar/mtsa.jar ] || [ ! -f artifact/jar/javabdd.jar ]; then
    echo "ERROR: artifact/jar/mtsa.jar and artifact/jar/javabdd.jar are required" >&2
    exit 1
fi

if [ "${1:-}" != "--export" ]; then
    docker build -t "$IMAGE" .
    echo "Image ready: $IMAGE"
    exit 0
fi

mkdir -p image
docker buildx inspect artifact-builder >/dev/null 2>&1 \
    || docker buildx create --name artifact-builder --driver docker-container >/dev/null
for ARCH in amd64 arm64; do
    OUT="image/tacas27-gr1-${ARCH}.tar.gz"
    echo "== linux/${ARCH} -> ${OUT}"
    docker buildx build --builder artifact-builder --platform "linux/${ARCH}" \
        -t "$IMAGE" --output "type=docker,dest=-" . | gzip -9 > "$OUT"
    ls -lh "$OUT"
done
echo
echo "Base image digest (pin it in the Dockerfile):"
docker buildx imagetools inspect eclipse-temurin:21-jre-noble | grep -m1 Digest || true
