#!/usr/bin/env bash
set -euo pipefail
mode="${SYNC_MODE:-auto}"
out="$RUNNER_TEMP/fc-candidate"
mkdir -p "$out"
base="$(git rev-parse HEAD)"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
gh api "repos/$GITHUB_REPOSITORY/releases/latest" > "$out/previous.json"
previous="$(jq -r .tag_name "$out/previous.json")"
test "$previous" = "v$(sed -n 's/^versionName=//p' fc/version.properties)"
oldcode="$(sed -n 's/^versionCode=//p' fc/version.properties)"
oldname="${previous#v}"
git fetch origin --tags
git merge-base --is-ancestor "refs/tags/$previous" HEAD
synced="$(jq -r .synced fc/upstream-checkpoint.json)"
published="$(jq -r .released fc/upstream-checkpoint.json)"
git fetch --no-tags https://github.com/rezapranata089-bit/Zenith.git +refs/heads/main:refs/remotes/zenith/main
tip="$(git rev-parse refs/remotes/zenith/main)"
git merge-base --is-ancestor "$synced" HEAD
git merge-base --is-ancestor "$published" "refs/tags/$previous"
test "$(git merge-base "$tip" HEAD)" = "$synced"
test "$(git merge-base "$tip" "refs/tags/$previous")" = "$published"
git merge-base --is-ancestor "$synced" "$tip"
python3 -m unittest discover -s fc -p 'test_upstream_batch_plan.py'
python3 fc/upstream_batch_plan.py "$synced" "$tip" "$published" "$mode" > "$out/plan.tsv"
export FC_VERSION_CODE="$oldcode" FC_VERSION_NAME="$oldname"
printf 'FC_VERSION_CODE=%s\nFC_VERSION_NAME=%s\n' "$oldcode" "$oldname" >> "$GITHUB_ENV"
python3 fc/check-materialized-source.py
python3 -m pip install Pillow
python3 -m unittest discover -s fc/branding -p 'test_*.py'
python3 -m unittest discover -s fc/spatial-audio/headphone-force -p 'test_*.py'
validate() {
  env -u GH_TOKEN bash ./gradlew :app:compileProdReleaseKotlin :app:testProdReleaseUnitTest :app:processProdReleaseMainManifest --build-cache --stacktrace -Dorg.gradle.jvmargs="-Xmx5g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8"
  python3 fc/verify-upgrade-manifest.py
  git diff --exit-code
}
bash fc/run-upstream-batches.sh "$out/plan.tsv" "$out/progress.json" "$synced"
synced="$(jq -r .synced "$out/progress.json")"
batches="$(jq -r .batches "$out/progress.json")"
blocked="$(jq -r .blocked "$out/progress.json")"
printf 'blocked=%s\n' "$blocked" >> "$GITHUB_OUTPUT"
if [[ "$blocked" == true && ( "$mode" == validate || "$batches" == 0 ) ]]; then
  echo "No validated progress can be promoted"; exit 1
fi
count="$(git rev-list --count "$published..$synced")"
release=false
if [[ "$blocked" == false && ( "$mode" == release || "$mode" == corrective || ( "$mode" == auto && "$count" -ge 50 ) ) ]]; then release=true; fi
# sync and validate modes never publish, even above the release threshold.
if [[ "$mode" == validate ]]; then
  if (( batches == 0 )); then python3 fc/check-materialized-source.py; validate; fi
  echo "Validation complete; no main promotion or release."
  printf 'changed=false\nrelease=false\n' >> "$GITHUB_OUTPUT"
  exit 0
fi
if [[ "$release" == false && "$batches" == 0 ]]; then
  echo "No full sync batch or release threshold reached."
  printf 'changed=false\nrelease=false\n' >> "$GITHUB_OUTPUT"
  exit 0
fi
if (( batches > 0 )); then
  prefix="$RUNNER_TEMP/fc-prefix"
  mkdir -p "$prefix"
  cp "$out/previous.json" "$prefix/previous.json"
  prefix_commit="$(git rev-parse HEAD)"
  prefix_tree="$(git rev-parse HEAD^{tree})"
  git branch -f fc-candidate "$prefix_commit"
  git bundle create "$prefix/candidate.bundle" refs/heads/fc-candidate "^$base"
  jq -nc --arg base "$base" --arg candidate "$prefix_commit" --arg tree "$prefix_tree" --arg upstream "$synced" --arg previous "$previous" --argjson blocked "$blocked" '{base:$base,candidate:$candidate,tree:$tree,upstream:$upstream,previous:$previous,release:false,blocked:$blocked}' > "$prefix/candidate.json"
  (cd "$prefix" && sha256sum candidate.json candidate.bundle previous.json > SHA256SUMS)
fi
stable="$(gh api repos/rezapranata089-bit/Zenith/releases/latest --jq .tag_name)"
[[ "$stable" =~ ^v[0-9]+(\.[0-9]+)+$ ]]
if [[ "$release" == true ]]; then
  # A stable release may lie beyond a partial backlog batch. Do not use a version
  # label for an upstream tag which is not actually in the candidate.
  git fetch --no-tags https://github.com/rezapranata089-bit/Zenith.git "+refs/tags/$stable:refs/tags/upstream/$stable"
  if ! git merge-base --is-ancestor "refs/tags/upstream/$stable^{commit}" "$synced"; then
    stable="v$(sed -n 's/^upstreamVersion=//p' fc/version.properties)"
  fi
  STABLE_VERSION="$stable" python3 - <<'PY'
from pathlib import Path
import os,re
p=Path("fc/version.properties")
s=p.read_text()
props=dict(l.split("=",1) for l in s.splitlines() if l.strip() and not l.startswith("#"))
parent=os.environ["STABLE_VERSION"].removeprefix("v")
version=lambda v:tuple(map(int,v.split(".")))
assert version(parent)>=version(props["upstreamVersion"])
revision=int(props["revision"])+1 if version(parent)==version(props["upstreamVersion"]) else 1
code=int(props["versionCode"])+1
name=f"{parent}.{revision}"
assert code<=2100000000 and version(name)>version(props["versionName"])
for k,v in {"upstreamVersion":parent,"revision":revision,"versionCode":code,"versionName":name}.items():
    s,n=re.subn(rf"(?m)^{k}=.*$",lambda m:f"{k}={v}",s)
    assert n==1
p.write_text(s)
PY
  export FC_VERSION_CODE="$(sed -n 's/^versionCode=//p' fc/version.properties)"
  export FC_VERSION_NAME="$(sed -n 's/^versionName=//p' fc/version.properties)"
  jq --arg sha "$synced" '.released=$sha' fc/upstream-checkpoint.json > "$out/checkpoint.tmp"
  mv "$out/checkpoint.tmp" fc/upstream-checkpoint.json
  git add fc/version.properties fc/upstream-checkpoint.json
  git diff --cached --check
  git commit -m "Prepare signed release v$FC_VERSION_NAME ($count upstream commits)"
fi
candidate="$(git rev-parse HEAD)"
tree="$(git rev-parse HEAD^{tree})"
git merge-base --is-ancestor "$synced" "$candidate"
git branch -f fc-candidate "$candidate"
git bundle create "$out/candidate.bundle" refs/heads/fc-candidate "^$base"
git bundle verify "$out/candidate.bundle"
jq -nc --arg base "$base" --arg candidate "$candidate" --arg tree "$tree" --arg upstream "$synced" --arg stable "$stable" --arg previous "$previous" --arg name "$FC_VERSION_NAME" --argjson code "$FC_VERSION_CODE" --argjson oldcode "$oldcode" --argjson count "$count" --argjson batches "$batches" --argjson release "$release" --argjson blocked "$blocked" '{blocked:$blocked,base:$base,candidate:$candidate,tree:$tree,upstream:$upstream,stable:$stable,previous:$previous,versionName:$name,versionCode:$code,previousCode:$oldcode,upstreamCount:$count,batches:$batches,release:$release}' > "$out/candidate.json"
printf 'FC_VERSION_NAME=%s\nFC_VERSION_CODE=%s\n' "$FC_VERSION_NAME" "$FC_VERSION_CODE" >> "$GITHUB_ENV"
printf 'changed=true\nrelease=%s\nversion=%s\ncount=%s\nbatches=%s\n' "$release" "$FC_VERSION_NAME" "$count" "$batches" >> "$GITHUB_OUTPUT"
if [[ "$release" == false ]]; then
  (cd "$out" && sha256sum candidate.json candidate.bundle previous.json > SHA256SUMS)
fi
echo "Validated $batches batches, $count upstream commits since last APK, release=$release"
