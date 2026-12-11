#!/usr/bin/env bash
set -euo pipefail
apk="$1"; name="$2"; code="$3"
tools="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n1)"
cert="$("$tools/apksigner" verify --print-certs "$apk" | awk '/certificate SHA-256 digest:/ {print tolower($NF); exit}')"
expected="$(tr -d '[:space:]:' < fc/signing-cert-sha256.txt | tr '[:upper:]' '[:lower:]')"
[[ "$cert" =~ ^[0-9a-f]{64}$ && "$cert" == "$expected" ]]
"$tools/aapt" dump badging "$apk" > "$RUNNER_TEMP/fc-recovery-badging"
grep -F "package: name='com.spotify.music' versionCode='$code' versionName='$name'" "$RUNNER_TEMP/fc-recovery-badging"
grep -Fx "application-label:'brrMusic'" "$RUNNER_TEMP/fc-recovery-badging"
grep -E "^native-code:.*'arm64-v8a'" "$RUNNER_TEMP/fc-recovery-badging"
grep -E "^native-code:.*'armeabi-v7a'" "$RUNNER_TEMP/fc-recovery-badging"
"$tools/zipalign" -c 4 "$apk"
"$tools/aapt" dump permissions "$apk" > "$RUNNER_TEMP/fc-recovery-permissions"
if grep -E "android\.permission\.(READ_MEDIA_AUDIO|READ_MEDIA_IMAGES|READ_MEDIA_VIDEO|READ_MEDIA_VISUAL_USER_SELECTED|READ_EXTERNAL_STORAGE|WRITE_EXTERNAL_STORAGE|MANAGE_EXTERNAL_STORAGE)" "$RUNNER_TEMP/fc-recovery-permissions"; then exit 1; fi
