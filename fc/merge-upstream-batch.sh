#!/usr/bin/env bash
set -euo pipefail
target="$1"
# Check upstream changes before a merge or conflict resolver can execute them.
upstream_base="$(git merge-base HEAD "$target")"
git diff --exit-code "$upstream_base" "$target" -- fc .github ":(exclude).github/workflows/build-apk.yml"
git merge --no-commit --no-ff "$target" || {
  while IFS= read -r path; do
    case "$path" in
      .github/workflows/build-apk.yml) git rm -f -- "$path" ;;
      build.gradle.kts) python3 fc/resolve-version-merge.py; git add -- "$path" ;;
      *) echo "Unresolved upstream source conflict: $path" >&2; exit 1 ;;
    esac
  done < <(git diff --name-only --diff-filter=U)
  test -z "$(git diff --name-only --diff-filter=U)"
}
test -f "$(git rev-parse --git-path MERGE_HEAD)"
# Reject changes to fork-owned CI/signing before running merged scripts.
git diff --cached --exit-code HEAD -- fc .github ":(exclude).github/workflows/build-apk.yml"

python3 - <<'PY'
from pathlib import Path
p=Path("app/src/main/java/com/music/zenith/MainActivity.kt")
s=p.read_text()
private="PlayerDeepLink.consume(com.music.zenith.applemusicblur.AppleBlurCore.bind(intent))"
if private in s:
    assert s.count(private)==1
    p.write_text(s.replace(private,"PlayerDeepLink.consume(intent)"))
p=Path("app/src/main/java/com/music/zenith/ui/AndroidAppUiHost.kt")
s=p.read_text()
private="AppleBlurCore.bind(AppSettings.swipeToPlayNext)"
if private in s:
    assert s.count(private)==1
    line="import com.music.zenith.applemusicblur.AppleBlurCore\n"
    assert s.count(line)==1
    p.write_text(s.replace(private,"AppSettings.swipeToPlayNext").replace(line,""))
PY
python3 fc/prepare-public-build.py
git rm -f --ignore-unmatch .github/workflows/build-apk.yml
git add -- app/src/main/java/com/music/zenith/MainActivity.kt app/src/main/java/com/music/zenith/ui/AndroidAppUiHost.kt settings.gradle.kts
python3 fc/check-materialized-source.py
git diff --cached --check
git diff --exit-code
