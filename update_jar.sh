#!/usr/bin/env bash
# [author, development machine] Builds MTSA and fills the artifact with:
#   artifact/jar/mtsa.jar, artifact/jar/javabdd.jar, artifact/jar/VERSION
#   source/mtsa-<commit>.tar.gz   (git archive of the same commit)
# Refuses to continue if the MTSA checkout has uncommitted changes under src/.
#   MTSA_DIR=/path/to/mtsa ./update_jar.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MTSA_DIR="${MTSA_DIR:-$HOME/Desktop/mtsa/maven-root/mtsa}"

cd "$MTSA_DIR"
if [ -n "$(git status --porcelain -- src)" ]; then
    echo "ERROR: uncommitted changes under src/ in $MTSA_DIR; commit them first:" >&2
    git status --porcelain -- src >&2
    exit 1
fi
COMMIT="$(git rev-parse HEAD)"
echo "Building MTSA $COMMIT in $MTSA_DIR ..."
MARKER="$(mktemp)"
mvn -q package -DskipTests

JAR="$(find target -maxdepth 1 -name 'mtsa-*-all.jar' -newer "$MARKER" | head -1)"
[ -z "$JAR" ] && JAR="$(find target -maxdepth 1 -name 'mtsa-*.jar' ! -name 'original-*' -newer "$MARKER" | head -1)"
rm -f "$MARKER"
[ -n "$JAR" ] || { echo "ERROR: the build produced no jar in $MTSA_DIR/target" >&2; exit 1; }
unzip -l "$JAR" | grep -q "ltsa/ui/LTSABatch.class" \
    || { echo "ERROR: $JAR does not contain ltsa/ui/LTSABatch" >&2; exit 1; }
BDD_JAR="$(find lib -maxdepth 1 -name 'javabdd-*.jar' | head -1)"
[ -n "$BDD_JAR" ] || { echo "ERROR: lib/javabdd-*.jar not found" >&2; exit 1; }

mkdir -p "$HERE/artifact/jar" "$HERE/source"
cp "$JAR" "$HERE/artifact/jar/mtsa.jar"
cp "$BDD_JAR" "$HERE/artifact/jar/javabdd.jar"
{
    echo "source_jar: $(basename "$JAR")"
    echo "javabdd_jar: $(basename "$BDD_JAR")"
    echo "built_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "branch: $(git rev-parse --abbrev-ref HEAD)"
    echo "commit: $COMMIT"
    echo "java: $(java -version 2>&1 | head -1)"
    echo "dirty: no"
} > "$HERE/artifact/jar/VERSION"

# Source of the whole repository at that commit (the maven module may be a subfolder).
REPO_ROOT="$(git rev-parse --show-toplevel)"
rm -f "$HERE"/source/mtsa-*.tar.gz
git -C "$REPO_ROOT" archive --format=tar.gz --prefix=mtsa/ \
    -o "$HERE/source/mtsa-${COMMIT:0:10}.tar.gz" "$COMMIT"

cat "$HERE/artifact/jar/VERSION"
ls -lh "$HERE/artifact/jar" "$HERE/source"
