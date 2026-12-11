#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fc-candidate"
tag="$(jq -r .previous "$out/candidate.json")"
code="$(jq -r .previousCode "$out/candidate.json")"
name="brrMusic-$tag.apk"
digest="$(jq -er --arg name "$name" '.assets[] | select(.name==$name and .state=="uploaded") | .digest' "$out/previous.json")"
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
mkdir -p "$RUNNER_TEMP/fc-old"
gh release download "$tag" --repo "$GITHUB_REPOSITORY" --pattern "$name" --dir "$RUNNER_TEMP/fc-old"
printf '%s  %s\n' "${digest#sha256:}" "$RUNNER_TEMP/fc-old/$name" | sha256sum -c -
tools="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n1)"
"$tools/aapt" dump badging "$RUNNER_TEMP/fc-old/$name" > "$RUNNER_TEMP/fc-old/badging"
grep -F "package: name='com.spotify.music' versionCode='$code' versionName='${tag#v}'" "$RUNNER_TEMP/fc-old/badging"
"$tools/apksigner" verify --print-certs "$RUNNER_TEMP/fc-old/$name" > "$RUNNER_TEMP/fc-old/cert"
actual="$(awk '/certificate SHA-256 digest:/ {print tolower($NF); exit}' "$RUNNER_TEMP/fc-old/cert")"
expected="$(tr -d '[:space:]:' < fc/signing-cert-sha256.txt | tr '[:upper:]' '[:lower:]')"
[[ "$actual" =~ ^[0-9a-f]{64}$ && "$actual" == "$expected" ]]
test "$FC_VERSION_CODE" -gt "$code"
echo "Previous published APK identity and certificate verified"
