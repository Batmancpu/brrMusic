#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fc-candidate"
mapfile -t apks < <(find app/build/outputs/apk/prod/release -maxdepth 1 -type f -name '*universal*.apk')
test "${#apks[@]}" = 1
cp "${apks[0]}" "$out/unsigned.apk"
(cd "$out" && sha256sum unsigned.apk candidate.json candidate.bundle previous.json > SHA256SUMS)
