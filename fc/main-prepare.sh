#!/usr/bin/env bash
# Work only on a runner-local candidate; no source promotion before verification.
set -euo pipefail
base="$(git rev-parse HEAD)"
out="$RUNNER_TEMP/fc-candidate"
mkdir -p "$out"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git fetch origin --tags
gh api "repos/$GITHUB_REPOSITORY/releases/latest" > "$out/previous.json"
previous="$(jq -r .tag_name "$out/previous.json")"
test "$previous" = "v$(sed -n 's/^versionName=//p' fc/version.properties)"
oldcode="$(sed -n 's/^versionCode=//p' fc/version.properties)"
git merge-base --is-ancestor "refs/tags/$previous" HEAD
stable="$(gh api repos/rezapranata089-bit/Zenith/releases/latest --jq .tag_name)"
[[ "$stable" =~ ^v[0-9]+(\.[0-9]+)+$ ]]
git fetch --no-tags https://github.com/rezapranata089-bit/Zenith.git +refs/heads/main:refs/remotes/zenith/main "+refs/tags/$stable:refs/tags/upstream/$stable"
upstream="$(git rev-parse refs/remotes/zenith/main)"
git merge-base --is-ancestor "refs/tags/upstream/$stable^{commit}" "$upstream"
echo "Upstream stable: $stable; main: $upstream"
if git merge-base --is-ancestor "$upstream" HEAD && git diff --quiet "refs/tags/$previous" HEAD -- app shared sharedUi canvas-web native gradle gradle.properties gradlew gradlew.bat settings.gradle.kts build.gradle.kts; then
  echo "No new application source; no redundant release."
  echo "changed=false" >> "$GITHUB_OUTPUT"
  exit 0
fi
if ! git merge-base --is-ancestor "$upstream" HEAD; then
  git merge --no-commit --no-ff "$upstream" || {
    while IFS= read -r path; do
      case "$path" in
        .github/workflows/build-apk.yml) git rm -f -- "$path" ;;
        build.gradle.kts) python3 fc/resolve-version-merge.py; git add -- "$path" ;;
        *) echo "Unresolved upstream source conflict: $path" >&2; exit 1 ;;
      esac
    done < <(git diff --name-only --diff-filter=U)
    test -z "$(git diff --name-only --diff-filter=U)"
    test -f "$(git rev-parse --git-path MERGE_HEAD)"
  }
fi
# Public fork cannot call an implementation only provided by the private module.
python3 - <<'PY'
from pathlib import Path
p = Path("app/src/main/java/com/music/zenith/MainActivity.kt")
s = p.read_text()
private = "PlayerDeepLink.consume(com.music.zenith.applemusicblur.AppleBlurCore.bind(intent))"
if private in s:
    assert s.count(private) == 1
    p.write_text(s.replace(private, "PlayerDeepLink.consume(intent)"))
    print("Adapted private-only intent binding to existing public fallback")
p = Path("app/src/main/java/com/music/zenith/ui/AndroidAppUiHost.kt")
s = p.read_text()
private = "AppleBlurCore.bind(AppSettings.swipeToPlayNext)"
if private in s:
    assert s.count(private) == 1
    import_line = "import com.music.zenith.applemusicblur.AppleBlurCore\n"
    assert s.count(import_line) == 1
    p.write_text(s.replace(private, "AppSettings.swipeToPlayNext").replace(import_line, ""))
    print("Adapted private-only swipe setting binding to existing public fallback")
PY
python3 fc/prepare-public-build.py
git rm -f --ignore-unmatch .github/workflows/build-apk.yml
STABLE_VERSION="$stable" python3 - <<'PY'
from pathlib import Path
import os, re
p = Path("fc/version.properties")
s = p.read_text()
props = dict(l.split("=", 1) for l in s.splitlines() if l.strip() and not l.startswith("#"))
parent = os.environ["STABLE_VERSION"].removeprefix("v")
version = lambda v: tuple(map(int, v.split(".")))
assert version(parent) >= version(props["upstreamVersion"])
revision = int(props["revision"]) + 1 if version(parent) == version(props["upstreamVersion"]) else 1
code = int(props["versionCode"]) + 1
name = f"{parent}.{revision}"
assert code <= 2100000000 and version(name) > version(props["versionName"])
for key, value in {"upstreamVersion":parent,"revision":revision,"versionCode":code,"versionName":name}.items():
    s, count = re.subn(rf"(?m)^{key}=.*$", lambda m: f"{key}={value}", s)
    assert count == 1
p.write_text(s)
PY
git add -- app/src/main/java/com/music/zenith/MainActivity.kt app/src/main/java/com/music/zenith/ui/AndroidAppUiHost.kt settings.gradle.kts fc/version.properties
python3 fc/check-materialized-source.py
git diff --cached --check
git diff --exit-code
code="$(sed -n 's/^versionCode=//p' fc/version.properties)"
name="$(sed -n 's/^versionName=//p' fc/version.properties)"
git commit -m "brrMusic v$name: integrate upstream main $upstream"
candidate="$(git rev-parse HEAD)"
tree="$(git rev-parse HEAD^{tree})"
git merge-base --is-ancestor "$upstream" "$candidate"
git branch -f fc-candidate "$candidate"
git bundle create "$out/candidate.bundle" refs/heads/fc-candidate "^$base"
git bundle verify "$out/candidate.bundle"
jq -nc --arg base "$base" --arg candidate "$candidate" --arg tree "$tree" --arg upstream "$upstream" --arg stable "$stable" --arg previous "$previous" --arg name "$name" --argjson code "$code" --argjson oldcode "$oldcode" '{base:$base,candidate:$candidate,tree:$tree,upstream:$upstream,stable:$stable,previous:$previous,versionName:$name,versionCode:$code,previousCode:$oldcode}' > "$out/candidate.json"
printf 'FC_VERSION_NAME=%s\nFC_VERSION_CODE=%s\n' "$name" "$code" >> "$GITHUB_ENV"
printf 'changed=true\nversion=%s\n' "$name" >> "$GITHUB_OUTPUT"
echo "Candidate $name / $code includes upstream $upstream"
