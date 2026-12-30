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
      app/src/main/java/com/music/zenith/data/LocalMediaRepository.kt|app/src/main/java/com/music/zenith/ui/screens/SettingsSheet.kt)
        "$reviewed" || exit 1
        # Preserve folder-only storage and fork branding in conflicting hunks.
        git show ":2:$path" > "$RUNNER_TEMP/ours"
        git show ":1:$path" > "$RUNNER_TEMP/base"
        git show ":3:$path" > "$RUNNER_TEMP/theirs"
        git merge-file --ours -p "$RUNNER_TEMP/ours" "$RUNNER_TEMP/base" "$RUNNER_TEMP/theirs" > "$path"
        git add -- "$path" ;;
      canvas-web/public/index.html)
        git show ":2:$path" > "$RUNNER_TEMP/canvas-index-ours"
        git show ":1:$path" > "$RUNNER_TEMP/canvas-index-base"
        git show ":3:$path" > "$RUNNER_TEMP/canvas-index-theirs"
        case "$target" in
          cfa2514c2730299d6118bcff7da0b81843c0abb9)
            # Upstream replaces the Canvas page's inline SVG icon set with
            # Flaticon Uicons. Preserve fork-overlapping hunks but carry the
            # required CDN policy and stylesheet imports so merged icon markup
            # can load. Guard this port to the reviewed upstream commit.
            git merge-file --ours -p "$RUNNER_TEMP/canvas-index-ours" "$RUNNER_TEMP/canvas-index-base" "$RUNNER_TEMP/canvas-index-theirs" > "$path"
            python3 - "$path" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
old = "style-src 'self' 'unsafe-inline'; img-src"
new = "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; font-src 'self' https://cdn.jsdelivr.net; img-src"
if new not in s:
    assert s.count(old) == 1, "Expected one Canvas CSP style-src entry"
    s = s.replace(old, new, 1)
links = (
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@flaticon/flaticon-uicons@3.3.1/css/regular/rounded.css">\n'
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@flaticon/flaticon-uicons@3.3.1/css/solid/rounded.css">\n'
)
if 'flaticon-uicons@3.3.1/css/regular/rounded.css' not in s:
    title_start = s.find("<title>")
    assert title_start >= 0 and s.find("<title>", title_start + 1) < 0, "Expected one HTML title element"
    title_end = s.find("</title>", title_start)
    assert title_end >= 0, "Expected the HTML title to close"
    insert_at = title_end + len("</title>")
    line_break = "" if insert_at < len(s) and s[insert_at] == "\\n" else "\\n"
    s = s[:insert_at] + line_break + links + s[insert_at:]
# Keep the modal markup and behavior consistent with the Uicons version.
import re
s, dialog_count = re.subn(
    r'<div class="dlgIcon">.*?</div>',
    '<div class="dlgIcon"><span class="fi fi-rr-trash"></span></div>',
    s, count=1, flags=re.S
)
assert dialog_count == 1, "Expected one Canvas confirmation icon container"
old_icon_code = """    const icon = dlg.querySelector(".dlgIcon svg");
    if (!dlg.dataset.icon) dlg.dataset.icon = icon.innerHTML;
    icon.innerHTML = opts.icon || dlg.dataset.icon;"""
new_icon_code = """    dlg.querySelector(".dlgIcon span").className = "fi " + (opts.icon || "fi-rr-trash");"""
if old_icon_code in s:
    s = s.replace(old_icon_code, new_icon_code, 1)
assert new_icon_code in s, "Expected Uicons confirmation icon handler"
old_signout = """icon: '<path d="M9 4H5v16h4"/><path d="M15 8l4 4-4 4"/><path d="M19 12H9"/>'"""
if old_signout in s:
    s = s.replace(old_signout, 'icon: "fi-rr-sign-out-alt"', 1)
assert 'icon: "fi-rr-sign-out-alt"' in s, "Expected Uicons sign-out icon"
base_css = "span.fi.fi { display: inline-flex; align-items: center; justify-content: center; font-size: inherit; color: inherit; line-height: 1; }"
if base_css not in s:
    css_anchor = "  .lazyEnd { grid-column: 1 / -1; height: 1px; }" + chr(10)
    if css_anchor in s:
        s = s.replace(css_anchor, css_anchor + "  " + base_css + chr(10), 1)
if ".dlgIcon span.fi.fi { font-size: 24px; }" not in s:
    css_anchor = "  .lazyEnd { grid-column: 1 / -1; height: 1px; }" + chr(10)
    if css_anchor in s:
        s = s.replace(css_anchor, css_anchor + "  .dlgIcon span.fi.fi { font-size: 24px; }" + chr(10), 1)
assert "font-src 'self' https://cdn.jsdelivr.net" in s
assert 'flaticon-uicons@3.3.1/css/regular/rounded.css' in s
assert 'flaticon-uicons@3.3.1/css/solid/rounded.css' in s
p.write_text(s)
PY
            ;;
          c5e9449453285e212f53e0091fbc4ea053850873)
            # Port the commit's theme, profile editor and lazy-list changes
            # while retaining fork-local hunks where upstream changed the same
            # HTML/CSS/JS lines. This is intentionally limited to this SHA.
            git merge-file --ours -p "$RUNNER_TEMP/canvas-index-ours" "$RUNNER_TEMP/canvas-index-base" "$RUNNER_TEMP/canvas-index-theirs" > "$path"
            ;;
          d5c9aabf23cf7b68705e6a5e17fcc4c32157f24f)
            # Upstream moves the Uicons assets from jsDelivr to Flaticon's
            # official CDN. Keep fork-owned Canvas UI, but port the exact
            # upstream CSP and stylesheet-host change for this commit only.
            cp "$RUNNER_TEMP/canvas-index-ours" "$path"
            python3 - "$path" <<'PY'
from pathlib import Path
import re
import sys
p = Path(sys.argv[1])
s = p.read_text()
old_csp = "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; font-src 'self' https://cdn.jsdelivr.net;"
new_csp = "style-src 'self' 'unsafe-inline' https://cdn-uicons.flaticon.com; font-src 'self' https://cdn-uicons.flaticon.com;"
if new_csp not in s:
    assert s.count(old_csp) == 1, "Expected one fork Uicons CSP policy"
    s = s.replace(old_csp, new_csp, 1)
old_regular = "https://cdn.jsdelivr.net/npm/@flaticon/flaticon-uicons@3.3.1/css/regular/rounded.css"
old_solid = "https://cdn.jsdelivr.net/npm/@flaticon/flaticon-uicons@3.3.1/css/solid/rounded.css"
new_regular = "https://cdn-uicons.flaticon.com/uicons-regular-rounded/css/uicons-regular-rounded.css"
new_solid = "https://cdn-uicons.flaticon.com/uicons-solid-rounded/css/uicons-solid-rounded.css"
if new_regular not in s:
    assert s.count(old_regular) == 1, "Expected one regular Uicons stylesheet"
    s = s.replace(old_regular, new_regular, 1)
if new_solid not in s:
    assert s.count(old_solid) == 1, "Expected one solid Uicons stylesheet"
    s = s.replace(old_solid, new_solid, 1)
# Repair the literal backslash-n accidentally persisted by the earlier resolver.
s = s.replace("</title>" + chr(92) + "n<link", "</title>" + chr(10) + "<link", 1)
assert new_regular in s and new_solid in s
assert "font-src 'self' https://cdn-uicons.flaticon.com" in s
assert "</title>" + chr(92) + "n<link" not in s
p.write_text(s)
PY
            ;;
          5d4f3f13a038b163aabb4bbe97a1623a3dcb0c9e)
            # This next upstream commit adds an icon-aware confirm dialog and
            # confirmed sign-out. Port its two exact hunks onto the merged
            # fork-owned page without replacing the fork's customizations.
            cp "$RUNNER_TEMP/canvas-index-ours" "$path"
            python3 - "$path" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
anchor = '    $("dlgOk").textContent = opts.ok;\n'
addition = (
    '    const icon = dlg.querySelector(".dlgIcon svg");\n'
    '    if (!dlg.dataset.icon) dlg.dataset.icon = icon.innerHTML;\n'
    '    icon.innerHTML = opts.icon || dlg.dataset.icon;\n'
)
if addition not in s:
    assert s.count(anchor) == 1, "Expected one fork askConfirm insertion point"
    s = s.replace(anchor, anchor + addition, 1)
old = """$("logout").onclick = () => {
  localStorage.removeItem("zc_session");
  renderAuth();
};"""
new = """$("logout").onclick = async () => {
  const sure = await askConfirm({
    title: "Sign out?",
    text: "You will need to sign in with Telegram again to upload and like canvases.",
    ok: "Sign out",
    icon: '<path d="M9 4H5v16h4"/><path d="M15 8l4 4-4 4"/><path d="M19 12H9"/>'
  });
  if (!sure) return;
  localStorage.removeItem("zc_session");
  renderAuth();
};"""
if new not in s:
    assert s.count(old) == 1, "Expected one fork sign-out handler to port"
    s = s.replace(old, new, 1)
assert 'icon.innerHTML = opts.icon || dlg.dataset.icon;' in s
assert 'const sure = await askConfirm({' in s
p.write_text(s)
PY
            ;;
          18e9be914b5346fce104a12d5b47a4720d1092b7)
            # Port the upstream Source Serif 4 heading treatment and its CDN
            # permissions while preserving brrMusic's title, theme, layout,
            # and fork-specific Canvas implementation.
            git merge-file --ours -p "$RUNNER_TEMP/canvas-index-ours" "$RUNNER_TEMP/canvas-index-base" "$RUNNER_TEMP/canvas-index-theirs" > "$path"
            python3 - "$path" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
old_csp = "style-src 'self' 'unsafe-inline' https://cdn-uicons.flaticon.com; font-src 'self' https://cdn-uicons.flaticon.com;"
new_csp = "style-src 'self' 'unsafe-inline' https://cdn-uicons.flaticon.com https://cdn.jsdelivr.net; font-src 'self' https://cdn-uicons.flaticon.com https://cdn.jsdelivr.net;"
if new_csp not in s:
    assert s.count(old_csp) == 1, "Expected one brrMusic Canvas CSP policy"
    s = s.replace(old_csp, new_csp, 1)
font_link = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/source-serif-4@5/500.css">'
if font_link not in s:
    anchor = '<link rel="stylesheet" href="https://cdn-uicons.flaticon.com/uicons-solid-rounded/css/uicons-solid-rounded.css">'
    assert s.count(anchor) == 1, "Expected one brrMusic solid Uicons stylesheet"
    s = s.replace(anchor, anchor + "\\n" + font_link, 1)
font_rule = '.upTitle, .prof h2, .loginCard h2 { font-family: "Source Serif 4", Georgia, "Times New Roman", serif; letter-spacing: -0.2px; }'
if font_rule not in s:
    anchor = '.upTitle, .prof h2, .loginCard h2 { font-weight: 500; }'
    assert s.count(anchor) == 1, "Expected one Canvas heading weight rule"
    s = s.replace(anchor, anchor + "\\n  " + font_rule, 1)
assert "font-src 'self' https://cdn-uicons.flaticon.com https://cdn.jsdelivr.net;" in s
assert font_link in s and font_rule in s
assert '<title>brrMusic | Canvas</title>' in s
p.write_text(s)
PY
            ;; 
          *)
            echo "No reviewed Canvas conflict resolver for upstream target $target" >&2
            exit 1
            ;;
        esac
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
