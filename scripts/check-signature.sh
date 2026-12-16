#!/usr/bin/env bash
# Usage: check-signature.sh "<artist>" <api-key>
curl -sS -G "https://zenith-signatures.zefoy.workers.dev/v1/signatures" \
  -H "x-app-key: $2" \
  --data-urlencode "artist=$1"
echo