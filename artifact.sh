#!/usr/bin/env bash
# Runs the artifact inside Docker. Results are written to ./results on the host.
#
#   ./artifact.sh check                  validate the setup (1 minute)
#   ./artifact.sh smoke                  smoke test (< 10 minutes)
#   ./artifact.sh subset                 representative subset of the paper (see README)
#   ./artifact.sh full                   full benchmark (days)
#   ./artifact.sh resume results/<run>   continue an interrupted run
#   ./artifact.sh results results/<run>  rebuild tables and figure of a run
#   ./artifact.sh estimate <level>       estimated running time of a level
#   ./artifact.sh configs                list configurations and techniques
#   ./artifact.sh shell                  bash inside the container
#   ./artifact.sh --help
#
# Optional environment variables:
#   ARTIFACT_MEMORY=10g   memory limit of the container
#   ARTIFACT_CPUS=2       CPU limit of the container
#   ARTIFACT_XMX=8g       Java heap (default 6g; keep ~2 GB below the available memory)
#   ARTIFACT_NATIVE=1     run without Docker (needs java >= 21 and python3 >= 3.11)
set -euo pipefail
cd "$(dirname "$0")"

IMAGE="tacas27-gr1:1.0"
mkdir -p results

# ---- Without Docker (e.g. directly in the TACAS VM) ----
if [ "${ARTIFACT_NATIVE:-0}" = "1" ]; then
    [ -e artifact/results ] || ln -s ../results artifact/results
    cd artifact
    exec python3 artifact.py "$@"
fi

# ---- With Docker ----
if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: docker not found. Install Docker (see README) or run with ARTIFACT_NATIVE=1." >&2
    exit 1
fi

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    case "$(uname -m)" in
        x86_64|amd64)  ARCH=amd64 ;;
        arm64|aarch64) ARCH=arm64 ;;
        *) echo "ERROR: unsupported architecture $(uname -m)" >&2; exit 1 ;;
    esac
    TAR="image/tacas27-gr1-${ARCH}.tar.gz"
    if [ -f "$TAR" ]; then
        echo "Loading Docker image from $TAR (only the first time) ..."
        docker load -i "$TAR"
    else
        echo "$TAR not found: building the image from the Dockerfile (needs network) ..."
        ./build_image.sh
    fi
fi

args=(--rm --init
      -v "$PWD/results":/artifact/results
      --user "$(id -u):$(id -g)")
[ -n "${ARTIFACT_MEMORY:-}" ] && args+=(--memory "$ARTIFACT_MEMORY")
[ -n "${ARTIFACT_CPUS:-}" ]   && args+=(--cpus "$ARTIFACT_CPUS")
[ -n "${ARTIFACT_XMX:-}" ]    && args+=(-e "ARTIFACT_XMX=$ARTIFACT_XMX")
[ -t 0 ] && [ -t 1 ] && args+=(-it)

if [ "${1:-}" = "shell" ]; then
    exec docker run "${args[@]}" -it --entrypoint bash "$IMAGE"
fi
exec docker run "${args[@]}" "$IMAGE" "$@"
