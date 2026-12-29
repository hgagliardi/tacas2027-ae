#!/usr/bin/env bash
# [author] Builds dist/tacas27-artifact.zip, the file uploaded to Zenodo.
# Run after ./build_image.sh --export. Refuses to package if something is missing.
set -euo pipefail
cd "$(dirname "$0")"

fail=0
need() { [ -e "$1" ] || { echo "MISSING: $1" >&2; fail=1; }; }
need artifact/jar/mtsa.jar
need artifact/jar/javabdd.jar
need artifact/jar/VERSION
need artifact/paper-results/full/results.csv
need image/tacas27-gr1-amd64.tar.gz
need image/tacas27-gr1-arm64.tar.gz
need LICENSE
ls source/*.tar.gz >/dev/null 2>&1 || { echo "MISSING: source/mtsa-<commit>.tar.gz" >&2; fail=1; }
if [ -f artifact/jar/VERSION ] && ! grep -q '^dirty: no' artifact/jar/VERSION; then
    echo "ERROR: artifact/jar/VERSION does not say 'dirty: no' (jar not built from a commit)" >&2
    fail=1
fi
if grep -rn --exclude-dir=results 'TODO(author)' README.md LICENSE Dockerfile artifact >/dev/null; then
    echo "Pending TODO(author):" >&2
    grep -rn --exclude-dir=results 'TODO(author)' README.md LICENSE Dockerfile artifact >&2
    fail=1
fi
[ "$fail" = 0 ] || { echo "Not packaged." >&2; exit 1; }

rm -rf dist && mkdir -p dist/tacas27-artifact
cp -r README.md LICENSE artifact.sh build_image.sh Dockerfile .dockerignore \
      artifact image source dist/tacas27-artifact/
rm -rf dist/tacas27-artifact/artifact/results
find dist -name __pycache__ -prune -exec rm -rf {} +
find dist -name .DS_Store -delete
(cd dist && zip -qr tacas27-artifact.zip tacas27-artifact)
ls -lh dist/tacas27-artifact.zip
sha256sum dist/tacas27-artifact.zip 2>/dev/null || shasum -a 256 dist/tacas27-artifact.zip
