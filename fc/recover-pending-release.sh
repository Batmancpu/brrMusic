#!/usr/bin/env bash
set -euo pipefail
ref="$1"
[[ "$ref" =~ ^refs/tags/pending-release/[0-9]+$ ]]
run="${ref##*/}"
out="$RUNNER_TEMP/fc-candidate"
(cd "$out" && sha256sum -c SHA256SUMS)
candidate="$(jq -er .candidate "$out/candidate.json")"
test "$(git ls-remote origin "$ref" | cut -f1)" = "$candidate"
version="$(jq -er .versionName "$out/candidate.json")"
code="$(jq -er .versionCode "$out/candidate.json")"
bash fc/verify-signed-asset.sh "$out/brrMusic-v$version.apk" "$version" "$code"
echo "Verified retained signed candidate from run $run; resume publication"
PENDING_RUN="$run" bash fc/main-publish.sh
