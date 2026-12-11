#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fc-candidate"
(cd "$out" && sha256sum -c SHA256SUMS)
base="$(jq -r .base "$out/candidate.json")"
candidate="$(jq -r .candidate "$out/candidate.json")"
tree="$(jq -r .tree "$out/candidate.json")"
upstream="$(jq -r .upstream "$out/candidate.json")"
stable="$(jq -r .stable "$out/candidate.json")"
previous="$(jq -r .previous "$out/candidate.json")"
version="$(jq -r .versionName "$out/candidate.json")"
code="$(jq -r .versionCode "$out/candidate.json")"
tag="v$version"
name="brrMusic-$tag.apk"
apk="$out/$name"
digest="sha256:$(sha256sum "$apk" | cut -d' ' -f1)"
git bundle verify "$out/candidate.bundle"
git fetch "$out/candidate.bundle" refs/heads/fc-candidate:refs/heads/fc-candidate
test "$(git rev-parse fc-candidate)" = "$candidate"
test "$(git rev-parse "$candidate^{tree}")" = "$tree"
git merge-base --is-ancestor "$base" "$candidate"
git merge-base --is-ancestor "$upstream" "$candidate"
test "$(jq -r .release "$out/candidate.json")" = true
test "$(git show "$candidate:fc/upstream-checkpoint.json" | jq -r .released)" = "$upstream"
test "$(git show "$candidate:fc/version.properties" | sed -n 's/^versionCode=//p')" = "$code"
git fetch origin main
main="$(git rev-parse origin/main)"
latest="$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)"
[[ "$latest" == "$previous" || "$latest" == "$tag" ]]
[[ "$main" == "$base" || "$main" == "$candidate" ]] || { echo "Main changed during build; refusing to overwrite"; exit 1; }
pending="refs/tags/pending-release/${PENDING_RUN:-$GITHUB_RUN_ID}"
existing="$(git ls-remote origin "$pending^{}" | cut -f1)"
if [[ -z "$existing" && -n "$(git ls-remote origin "$pending")" ]]; then
  echo "Unexpected non-annotated pending ref"; exit 1
fi
if [[ -z "$existing" ]]; then
  test "$main" = "$base"
  test "$latest" = "$previous"
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  jq -c --arg digest "$digest" '. + {apkDigest:$digest}' "$out/candidate.json" > "$out/pending.json"
  git tag -a "${pending#refs/tags/}" "$candidate" -F "$out/pending.json"
  git push origin "$pending:$pending"
else
  test "$existing" = "$candidate"
  git fetch origin "$pending:$pending"
  git cat-file tag "$pending" | sed '1,/^$/d' > "$out/pending.json"
  jq -e --arg candidate "$candidate" --arg digest "$digest" '.candidate==$candidate and .apkDigest==$digest' "$out/pending.json"
fi
printf '%s\n' "brrMusic $tag — upstream $stable" "" "Includes upstream main at $upstream; retains materialized brrMusic customizations. Same application ID and signing key; versionCode $code; no broad storage permissions." "" "Production tests, universal APK assembly and signature verification passed. Physical-device upgrade and listening tests were not performed." > "$out/notes.md"
gh api --paginate "repos/$GITHUB_REPOSITORY/releases?per_page=100" > "$out/releases.json"
mapfile -t ids < <(jq -r --arg tag "$tag" '.[] | select(.tag_name == $tag) | .id' "$out/releases.json")
if [[ "${#ids[@]}" == 0 ]]; then
  test "$latest" = "$previous"
  id="$(gh api --method POST "repos/$GITHUB_REPOSITORY/releases" -f tag_name="$tag" -f target_commitish="$candidate" -f name="brrMusic $tag" -f body="$(cat "$out/notes.md")" -F draft=true --jq .id)"
elif [[ "${#ids[@]}" == 1 ]]; then
  id="${ids[0]}"
else
  echo "Duplicate release tag"; exit 1
fi
[[ "$id" =~ ^[0-9]+$ ]]
gh api "repos/$GITHUB_REPOSITORY/releases/$id" > "$out/draft.json"
jq -e --arg tag "$tag" --arg target "$candidate" '.tag_name==$tag and .target_commitish==$target' "$out/draft.json"
# A failed upload can leave a zero-byte starter asset. Delete only that
# exact incomplete asset, never an uploaded APK or unexpected asset.
starter="$(jq -r --arg name "$name" '.assets[] | select(.name==$name and .state=="starter" and .size==0) | .id' "$out/draft.json")"
if [[ -n "$starter" ]]; then
  [[ "$starter" =~ ^[0-9]+$ ]]
  test "$(jq -r .draft "$out/draft.json")" = true
  gh api --method DELETE "repos/$GITHUB_REPOSITORY/releases/assets/$starter"
  gh api "repos/$GITHUB_REPOSITORY/releases/$id" > "$out/draft.json"
fi
if [[ "$(jq '.assets|length' "$out/draft.json")" == 0 ]]; then
  test "$(jq -r .draft "$out/draft.json")" = true
  curl --fail-with-body --silent --show-error -X POST -H "Authorization: Bearer $GH_TOKEN" -H 'Content-Type: application/vnd.android.package-archive' --data-binary @"$apk" "https://uploads.github.com/repos/$GITHUB_REPOSITORY/releases/$id/assets?name=$name" > "$out/upload.json"
fi
for attempt in 1 2 3 4 5; do
  gh api "repos/$GITHUB_REPOSITORY/releases/$id" > "$out/draft.json"
  if jq -e --arg name "$name" --arg digest "$digest" '(.assets|length)==1 and ([.assets[]|select(.name==$name and .digest==$digest and .state=="uploaded")]|length)==1' "$out/draft.json" >/dev/null; then break; fi
  sleep 3
done
jq -e --arg name "$name" --arg digest "$digest" '(.assets|length)==1 and ([.assets[]|select(.name==$name and .digest==$digest and .state=="uploaded")]|length)==1' "$out/draft.json"
if [[ "$main" == "$base" ]]; then
  test "$latest" = "$previous"
  git push origin "$candidate:refs/heads/main"
fi
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$candidate"
if [[ "$(jq -r .draft "$out/draft.json")" == true ]]; then
  gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$id" -F draft=false -f make_latest=true --jq '{id,tag_name,draft,html_url}'
fi
test "$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)" = "$tag"
test "$(git ls-remote origin "refs/tags/$tag" | cut -f1)" = "$candidate"
pending_object="$(git ls-remote origin "$pending" | cut -f1)"
[[ "$pending_object" =~ ^[0-9a-f]{40}$ ]]
test "$(git ls-remote origin "$pending^{}" | cut -f1)" = "$candidate"
git push --force-with-lease="$pending:$pending_object" origin ":$pending"
echo "Published verified brrMusic $tag from upstream $upstream"
printf 'version=%s\n' "$version" >> "$GITHUB_OUTPUT"
