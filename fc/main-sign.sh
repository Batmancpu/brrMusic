#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fc-candidate"
tools="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n1)"
test -n "$FC_SIGNING_KEY_PASSWORD"
test -f fc/signing-key.p12
mapfile -t apks < <(find app/build/outputs/apk/prod/release -maxdepth 1 -type f -name '*universal*.apk')
test "${#apks[@]}" = 1
apk="$out/brrMusic-v$FC_VERSION_NAME.apk"
"$tools/apksigner" sign --ks fc/signing-key.p12 --ks-type PKCS12 --ks-key-alias fczenith --ks-pass env:FC_SIGNING_KEY_PASSWORD --key-pass env:FC_SIGNING_KEY_PASSWORD --out "$apk" "${apks[0]}"
"$tools/apksigner" verify --verbose --print-certs "$apk" > "$out/signature.txt"
actual="$(awk '/certificate SHA-256 digest:/ {print tolower($NF); exit}' "$out/signature.txt")"
expected="$(tr -d '[:space:]:' < fc/signing-cert-sha256.txt | tr '[:upper:]' '[:lower:]')"
[[ "$actual" =~ ^[0-9a-f]{64}$ && "$actual" == "$expected" ]]
"$tools/zipalign" -c 4 "$apk"
"$tools/aapt" dump badging "$apk" > "$out/badging.txt"
grep -F "package: name='com.spotify.music' versionCode='$FC_VERSION_CODE' versionName='$FC_VERSION_NAME'" "$out/badging.txt"
grep -Fx "application-label:'brrMusic'" "$out/badging.txt"
grep -E "^native-code:.*'arm64-v8a'" "$out/badging.txt"
grep -E "^native-code:.*'armeabi-v7a'" "$out/badging.txt"
"$tools/aapt" dump permissions "$apk" > "$out/permissions.txt"
if grep -E "android\.permission\.(READ_MEDIA_AUDIO|READ_MEDIA_IMAGES|READ_MEDIA_VIDEO|READ_MEDIA_VISUAL_USER_SELECTED|READ_EXTERNAL_STORAGE|WRITE_EXTERNAL_STORAGE|MANAGE_EXTERNAL_STORAGE)" "$out/permissions.txt"; then
  echo "Broad storage permission in signed APK"; exit 1
fi
(cd "$out" && sha256sum "brrMusic-v$FC_VERSION_NAME.apk" candidate.json candidate.bundle previous.json > SHA256SUMS)
echo "Signed universal APK verified with permanent certificate"
