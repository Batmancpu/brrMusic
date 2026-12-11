#!/usr/bin/env bash
# Produce a reproducible, complete source delta before running Gradle.
set -euo pipefail
out="$1"
mkdir -p "$out"
git diff --check HEAD
git add -A -- app shared sharedUi settings.gradle.kts build.gradle.kts fc/icon
git diff --exit-code
git diff --cached --check
git diff --cached --name-only | python3 -c 'import sys; allowed=("app/","shared/","sharedUi/","fc/icon/"); files=sys.stdin.read().splitlines(); assert files and all(p.startswith(allowed) or p in ("settings.gradle.kts","build.gradle.kts") for p in files), "Unexpected staged path"'
git diff --cached --binary --full-index HEAD > "$out/integrated-source.patch"
tree="$(git write-tree)"
idx="$(mktemp)"
rm "$idx"
trap 'rm -f "$idx"' EXIT
GIT_INDEX_FILE="$idx" git read-tree HEAD
GIT_INDEX_FILE="$idx" git apply --cached --check "$out/integrated-source.patch"
GIT_INDEX_FILE="$idx" git apply --cached "$out/integrated-source.patch"
test "$(GIT_INDEX_FILE="$idx" git write-tree)" = "$tree"
printf 'base=%s\ntree=%s\nversionCode=%s\nversionName=%s\n' "$(git rev-parse HEAD)" "$tree" "$FC_VERSION_CODE" "$FC_VERSION_NAME" > "$out/source.properties"
(cd "$out" && sha256sum integrated-source.patch source.properties candidate.json > SHA256SUMS)
echo "Integrated source tree reproduced exactly: $tree"
