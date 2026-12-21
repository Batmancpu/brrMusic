#!/usr/bin/env bash
set -euo pipefail
target="$1"
bash fc/merge-upstream-batch.sh "$target" || exit 41
# The Rust DSP crate first appears in the upstream source merge. Build it only
# after that merge, then expose the host library to the JVM unit-test process.
if [[ -f native/zenith_dsp/Cargo.toml ]]; then
  cargo test --manifest-path native/zenith_dsp/Cargo.toml || exit 42
  cargo build --release --manifest-path native/zenith_dsp/Cargo.toml || exit 42
  native_lib="$GITHUB_WORKSPACE/native/zenith_dsp/target/release"
  export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:+$JAVA_TOOL_OPTIONS }-Djava.library.path=$native_lib"
  if [[ -n "${GITHUB_ENV:-}" ]] && ! grep -q '^JAVA_TOOL_OPTIONS=' "$GITHUB_ENV"; then
    printf 'JAVA_TOOL_OPTIONS=%s\n' "$JAVA_TOOL_OPTIONS" >> "$GITHUB_ENV"
  fi
fi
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
