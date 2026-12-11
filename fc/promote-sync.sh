#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fc-candidate"
(cd "$out" && sha256sum -c SHA256SUMS)
base="$(jq -r .base "$out/candidate.json")"
candidate="$(jq -r .candidate "$out/candidate.json")"
tree="$(jq -r .tree "$out/candidate.json")"
upstream="$(jq -r .upstream "$out/candidate.json")"
previous="$(jq -r .previous "$out/candidate.json")"
test "$(jq -r .release "$out/candidate.json")" = false
git bundle verify "$out/candidate.bundle"
git fetch "$out/candidate.bundle" refs/heads/fc-candidate:refs/heads/fc-candidate
test "$(git rev-parse fc-candidate)" = "$candidate"
test "$(git rev-parse "$candidate^{tree}")" = "$tree"
git merge-base --is-ancestor "$base" "$candidate"
git merge-base --is-ancestor "$upstream" "$candidate"
test "$(git show "$candidate:fc/upstream-checkpoint.json" | jq -r .synced)" = "$upstream"
test "$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)" = "$previous"
git fetch origin main
main="$(git rev-parse origin/main)"
if [[ "$main" == "$base" ]]; then git push origin "$candidate:refs/heads/main"; else test "$main" = "$candidate"; fi
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$candidate"
echo "Promoted validated sync commits to main; no APK published"
