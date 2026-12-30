#!/usr/bin/env bash
# Continue automatic upstream integration immediately after a successful
# validated batch/release, rather than waiting for the next three-hour cron.
set -euo pipefail

repo="${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}"

read_api() {
  local attempt
  for attempt in 1 2 3; do
    if gh api "$@"; then return 0; fi
    sleep "$((attempt * 2))"
  done
  return 1
}

head="$(read_api "repos/$repo/git/ref/heads/main" --jq .object.sha)"
state="$(read_api "repos/$repo/contents/fc/upstream-checkpoint.json?ref=$head" --jq .content | base64 --decode)"
synced="$(jq -er .synced <<< "$state")"
released="$(jq -er .released <<< "$state")"
[[ "$synced" =~ ^[0-9a-f]{40}$ && "$released" =~ ^[0-9a-f]{40}$ ]]

status="$(read_api "repos/rezapranata089-bit/Zenith/compare/$synced...main" --jq '{ahead_by,behind_by,status}')"
test "$(jq -er .behind_by <<< "$status")" = 0
ahead="$(jq -er .ahead_by <<< "$status")"

if [[ "$released" == "$synced" ]]; then
  since=0
else
  released_compare="$(read_api "repos/rezapranata089-bit/Zenith/compare/$released...$synced" --jq '{ahead_by,behind_by}')"
  test "$(jq -er .behind_by <<< "$released_compare")" = 0
  since="$(jq -er .ahead_by <<< "$released_compare")"
fi

total=$((ahead + since))
echo "Post-batch upstream check: $ahead not yet synced; $since synced since last APK; $total total pending."

# Match the automatic run gate exactly: sync another small batch once at least
# three new commits are available, or complete a release once 50 are pending.
if (( ahead >= 3 || total >= 50 )); then
  echo "Upstream backlog remains; dispatching the next automatic batch immediately."
  gh workflow run brrmusic-main-release.yml --repo "$repo" --ref main -f mode=auto
else
  echo "No automatic batch threshold remains; the next scheduled check will catch later upstream pushes."
fi
