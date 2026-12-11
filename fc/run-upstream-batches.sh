#!/usr/bin/env bash
# Retain validated prefix. Only a compile/test failure permits one cumulative
# lookahead, which includes the failed commits and never skips a dependency.
set -euo pipefail
plan="$1"; result="$2"; synced="$3"
batches=0; blocked=false
mapfile -t lines < "$plan"
for ((i=0; i<${#lines[@]}; i++)); do
  IFS=$'\t' read -r target size <<< "${lines[i]}"
  [[ -n "$target" ]] || continue
  before="$(git rev-parse HEAD)"
  test "$(git rev-list --count "$synced..$target")" = "$size"
  echo "::group::Upstream batch: $size commits to $target"
  rc=0
  bash fc/validate-upstream-batch.sh "$target" || rc=$?
  if (( rc != 0 )); then
    git reset --hard "$before"
    git clean -fd -- app shared sharedUi canvas-web
    if (( rc == 42 && i+1 < ${#lines[@]} )); then
      i=$((i+1))
      IFS=$'\t' read -r target _ <<< "${lines[i]}"
      echo "::warning::Trying one cumulative repair through $target"
      rc=0
      bash fc/validate-upstream-batch.sh "$target" || rc=$?
      if (( rc != 0 )); then git reset --hard "$before"; git clean -fd -- app shared sharedUi canvas-web; fi
    fi
  fi
  if (( rc != 0 )); then
    blocked=true
    echo "::error::Upstream blocked at $target (exit $rc); retaining validated prefix"
    echo "::endgroup::"
    break
  fi
  git merge-base --is-ancestor "$target" HEAD
  synced="$target"
  batches=$((batches+1))
  echo "::endgroup::"
done
jq -nc --arg synced "$synced" --argjson batches "$batches" --argjson blocked "$blocked" '{synced:$synced,batches:$batches,blocked:$blocked}' > "$result"
