#!/usr/bin/env bash
set -euo pipefail
test "$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)" = v16.2.9.1
test "$(gh api --paginate "repos/$GITHUB_REPOSITORY/pulls?state=open&per_page=100" --jq '.[].number' | wc -l)" = 0
git fetch --no-tags origin '+refs/heads/*:refs/remotes/origin/*'
mapfile -t expected < <(cut -f2 fc/branch-archive.tsv | sort)
mapfile -t existing < <(git ls-remote --heads origin | awk '{sub(/^refs\/heads\//,"",$2); if($2!="main") print $2}' | sort)
if [[ "${#existing[@]}" != 0 ]]; then
  diff <(printf '%s\n' "${expected[@]}") <(printf '%s\n' "${existing[@]}")
fi
tags=()
deletes=()
leases=()
while IFS=$'\t' read -r sha branch; do
  tag="archive/$branch"
  ref="refs/tags/$tag"
  remote="$(git ls-remote origin "$ref" | cut -f1)"
  actual="$(git ls-remote origin "refs/heads/$branch" | cut -f1)"
  if [[ -n "$actual" ]]; then
    test "$actual" = "$sha"
    if git merge-base --is-ancestor "$sha" origin/main; then
      echo "Merged branch: $branch"
    else
      echo "Historical unmerged tip retained in tag: $branch"
    fi
    if [[ -z "$remote" ]]; then
      git tag "$tag" "$sha"
      tags+=("$ref:$ref")
    else
      test "$remote" = "$sha"
    fi
    deletes+=(":refs/heads/$branch")
    leases+=("--force-with-lease=refs/heads/$branch:$sha")
  else
    test "$remote" = "$sha"
  fi
done < fc/branch-archive.tsv
if (( ${#tags[@]} )); then git push --atomic origin "${tags[@]}"; fi
while IFS=$'\t' read -r sha branch; do
  test "$(git ls-remote origin "refs/tags/archive/$branch" | cut -f1)" = "$sha"
done < fc/branch-archive.tsv
if (( ${#deletes[@]} )); then git push --atomic "${leases[@]}" origin "${deletes[@]}"; fi
test "$(git ls-remote --heads origin | awk '{print $2}')" = refs/heads/main
echo "Only main remains; all 16 previous branch tips preserved as archive tags"
