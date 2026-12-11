#!/usr/bin/env bash
set -euo pipefail
target="$1"
bash fc/merge-upstream-batch.sh "$target" || exit 41
jq --arg sha "$target" '.synced=$sha' fc/upstream-checkpoint.json > "$RUNNER_TEMP/fc-checkpoint.tmp"
mv "$RUNNER_TEMP/fc-checkpoint.tmp" fc/upstream-checkpoint.json
git add fc/upstream-checkpoint.json
git diff --cached --check
before="$(git write-tree)"
env -u GH_TOKEN bash ./gradlew :app:compileProdReleaseKotlin :app:testProdReleaseUnitTest :app:processProdReleaseMainManifest --build-cache --stacktrace -Dorg.gradle.jvmargs="-Xmx5g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8" || exit 42
python3 fc/verify-upgrade-manifest.py
git diff --exit-code
test "$(git write-tree)" = "$before"
git commit -m "Sync upstream through $target (validated)"
