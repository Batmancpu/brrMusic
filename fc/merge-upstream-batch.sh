#!/usr/bin/env bash
set -euo pipefail
target="$1"
# Check upstream changes before a merge or conflict resolver can execute them.
upstream_base="$(git merge-base HEAD "$target")"
# Never import either project's automation. Restore the entire tracked
# metadata tree from HEAD before executing any merged code.
git diff --exit-code "$upstream_base" "$target" -- fc
reviewed=false
case "$target" in
  818942f39886cce83fb42adf54cb116f9c32930f|2597f07abedfce3a5c5f43e75983dbf666dba075)
    [[ "$upstream_base" != 288d7e89b59380a18042baf38e34784aabd8c2f5 ]] || reviewed=true ;;
esac
git merge --no-commit --no-ff "$target" || {
  while IFS= read -r path; do
    case "$path" in
      .github/workflows/build-apk.yml) git rm -f -- "$path" ;;
       .github/*|README.md) git restore --source=HEAD --staged --worktree -- "$path" ;;
      app/src/main/java/com/music/zenith/data/settings/AppSettings.kt)
        # The upstream preferred-defaults commit (8228b419) was manually
        # ported into the fork-owned file before this batch. Keep that reviewed
        # result while allowing the surrounding upstream batch to merge.
        [[ "$target" == "6b257d72de2252226920154c770b9ca1cce60b23" ]] || exit 1
        git show ":2:$path" > "$RUNNER_TEMP/ours"
        git show ":1:$path" > "$RUNNER_TEMP/base"
        git show ":3:$path" > "$RUNNER_TEMP/theirs"
        git merge-file --ours -p "$RUNNER_TEMP/ours" "$RUNNER_TEMP/base" "$RUNNER_TEMP/theirs" > "$path"
        git add -- "$path" ;;
      app/src/main/java/com/music/zenith/data/LocalMediaRepository.kt|app/src/main/java/com/music/zenith/ui/screens/SettingsSheet.kt|canvas-web/public/index.html)
        "$reviewed" || exit 1
        # Preserve folder-only storage and fork branding in conflicting hunks.
        git show ":2:$path" > "$RUNNER_TEMP/ours"
        git show ":1:$path" > "$RUNNER_TEMP/base"
        git show ":3:$path" > "$RUNNER_TEMP/theirs"
        git merge-file --ours -p "$RUNNER_TEMP/ours" "$RUNNER_TEMP/base" "$RUNNER_TEMP/theirs" > "$path"
        git add -- "$path" ;;
      build.gradle.kts) python3 fc/resolve-version-merge.py; git add -- "$path" ;;
      *) echo "Unresolved upstream source conflict: $path" >&2; exit 1 ;;
    esac
  done < <(git diff --name-only --diff-filter=U)
  test -z "$(git diff --name-only --diff-filter=U)"
}
test -f "$(git rev-parse --git-path MERGE_HEAD)"
git restore --source=HEAD --staged --worktree -- .github README.md
if "$reviewed"; then
  pill=app/src/main/java/com/music/zenith/ui/components/floatingtabbar/GlassSelectionPill.kt
  sed -i '551s/[[:space:]]*$//' "$pill"
  git add -- "$pill"
fi
# Reject changes to fork-owned CI/signing before running merged scripts.
git diff --cached --exit-code HEAD -- fc .github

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
python3 fc/complete-locales.py
git add -- app/src/main/res/values-in/strings.xml app/src/main/res/values-ko/strings.xml
git rm -f --ignore-unmatch .github/workflows/build-apk.yml
git add -- app/src/main/java/com/music/zenith/MainActivity.kt app/src/main/java/com/music/zenith/ui/AndroidAppUiHost.kt settings.gradle.kts
python3 fc/check-materialized-source.py
git diff --cached --check
git diff --exit-code
