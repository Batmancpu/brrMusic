#!/usr/bin/env bash
set -euo pipefail
ref="$1"
[[ "$ref" =~ ^refs/tags/pending-release/[0-9]+$ ]]
run="${ref##*/}"
out="$RUNNER_TEMP/fc-candidate"
mkdir -p "$out"
git fetch origin "$ref:$ref"
git cat-file tag "$ref" | sed '1,/^$/d' > "$RUNNER_TEMP/fc-pending.json"
meta="$RUNNER_TEMP/fc-pending.json"
candidate="$(jq -er .candidate "$meta")"
base="$(jq -er .base "$meta")"
version="$(jq -er .versionName "$meta")"
code="$(jq -er .versionCode "$meta")"
digest="$(jq -er .apkDigest "$meta")"
previous="$(jq -er .previous "$meta")"
tag="v$version"
name="brrMusic-$tag.apk"
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
test "$(git rev-parse "$ref^{commit}")" = "$candidate"
test "$(git rev-parse "$candidate^{tree}")" = "$(jq -er .tree "$meta")"
git merge-base --is-ancestor "$base" "$candidate"
test "$(git show "$candidate:fc/version.properties" | sed -n 's/^versionCode=//p')" = "$code"
git fetch origin main
main="$(git rev-parse origin/main)"
[[ "$main" == "$base" || "$main" == "$candidate" ]]
if [[ -f "$out/SHA256SUMS" ]]; then
  (cd "$out" && sha256sum -c SHA256SUMS)
  test "$(jq -er .candidate "$out/candidate.json")" = "$candidate"
else
  # Expired artifact: recover the already uploaded asset directly using
  # the trusted tag's exact digest. Do not rebuild an already uploaded APK.
  id="$(gh api --paginate "repos/$GITHUB_REPOSITORY/releases?per_page=100" --jq ".[] | select(.tag_name == \"$tag\") | .id")"
  if [[ -n "$id" ]]; then
    [[ "$id" =~ ^[0-9]+$ ]]
    gh api "repos/$GITHUB_REPOSITORY/releases/$id" > "$out/draft.json"
    jq -e --arg target "$candidate" --arg tag "$tag" '.target_commitish==$target and .tag_name==$tag' "$out/draft.json"
    asset="$(jq -r --arg name "$name" --arg digest "$digest" '.assets[] | select(.name==$name and .digest==$digest and .state=="uploaded") | .id' "$out/draft.json")"
  else
    asset=""
  fi
  if [[ -z "$asset" ]]; then
    # Only an empty/zero-byte incomplete draft with main still at the old
    # checkpoint may be abandoned. The next run can rebuild the same version.
    test "$main" = "$base"
    test "$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)" = "$previous"
    if [[ -n "$id" ]]; then
      jq -e --arg name "$name" '.draft and all(.assets[]; .name==$name and .state=="starter" and .size==0)' "$out/draft.json"
      gh api --method DELETE "repos/$GITHUB_REPOSITORY/releases/$id"
    fi
    object="$(git ls-remote origin "$ref" | cut -f1)"
    git push --force-with-lease="$ref:$object" origin ":$ref"
    echo "::warning::Expired candidate never uploaded; safely cleared pending state. Next check can rebuild without changing version."
    exit 0
  fi
  [[ "$asset" =~ ^[0-9]+$ ]]
  gh api -H 'Accept: application/octet-stream' "repos/$GITHUB_REPOSITORY/releases/assets/$asset" > "$out/$name"
  jq 'del(.apkDigest)' "$meta" > "$out/candidate.json"
  gh api "repos/$GITHUB_REPOSITORY/releases/tags/$previous" > "$out/previous.json"
  git branch -f fc-candidate "$candidate"
  git bundle create "$out/candidate.bundle" refs/heads/fc-candidate "^$base"
  (cd "$out" && sha256sum "$name" candidate.json candidate.bundle previous.json > SHA256SUMS)
  # main-publish fetches the candidate branch from the bundle.
  git branch -D fc-candidate
fi
test "sha256:$(sha256sum "$out/$name" | cut -d' ' -f1)" = "$digest"
bash fc/verify-signed-asset.sh "$out/$name" "$version" "$code"
echo "Verified exact signed candidate from run $run; resume publication"
PENDING_RUN="$run" bash fc/main-publish.sh
