#!/usr/bin/env python3
"""Temporary, fail-closed UI rebrand applied only in the CI build workspace."""
from pathlib import Path
import re
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app/src/main"
SHARED = ROOT / "sharedUi/src/commonMain/composeResources"

def config_enabled():
    settings = dict(line.split("=", 1) for line in
        (x.strip() for x in (ROOT / "fc/branding/config.properties").read_text().splitlines())
        if line and not line.startswith("#"))
    if settings.get("enabled") not in ("true", "false"):
        raise SystemExit("Brand overlay requires enabled=true or enabled=false")
    return settings["enabled"] == "true"

def replace_once(value, old, new, path):
    count = value.count(old)
    if count != 1:
        raise SystemExit(f"Brand overlay stopped: {path}: expected one {old[:65]!r}, found {count}")
    return value.replace(old, new, 1)

def edit(relative, transform, *, allow_unchanged=False):
    path = ROOT / relative
    old = path.read_text(encoding="utf-8")
    new = transform(old, path)
    if old == new:
        if allow_unchanged:
            print(f"brrMusic resource already clean: {relative}")
            return
        raise SystemExit(f"Brand overlay stopped: no changes to {relative}")
    path.write_text(new, encoding="utf-8")
    print(f"brrMusic temporary UI overlay: {relative}")

def xml_text(value, path):
    # Upstream can legitimately remove the product name from translations.
    # Validate the resource even when no text needs replacing; never require a
    # cosmetic substitution in otherwise valid XML. Kotlin patches stay strict.
    if ET.fromstring(value).tag != "resources":
        raise SystemExit(f"Brand overlay stopped: unexpected resource root in {path}")
    # Modify human-readable text nodes, never resource identifiers or third-party brands.
    result = re.sub(r"(?<=>)[^<>]*(?=<)",
        lambda m: re.sub(r"\bZenith\b", "brrMusic", m.group(), flags=re.I),
        value)
    ET.fromstring(result)
    return result

def lyrics_card(value, path):
    """Remove the visible logo/watermark; support both reviewed upstream layouts.

    Zenith 2026-11-22 moved the mark from a footer band to the upper-right
    header. Do not remove any panel/lyrics/song-drawing code.
    """
    marker = "    // ── Brand ─"
    if value.count(marker) != 1:
        raise SystemExit("Lyrics brand section changed; review patch before releasing")
    if "private const val BRAND_BAND = 132f" in value:
        # Older layout: brand sits below panel and has a dedicated height band.
        end = "\n    bitmap\n"
        if value.count(end) != 1:
            raise SystemExit("Legacy lyrics footer layout changed; refusing patch")
        head, tail = value.split(marker, 1)
        removed, rest = tail.split(end, 1)
        if "drawLogo(" not in removed or "canvas.drawText(BRAND" not in removed:
            raise SystemExit("Legacy lyrics logo did not match reviewed layout")
        value = head + "    // No visual watermark on shared lyrics.\\n" + end + rest
        return replace_once(value, "private const val BRAND_BAND = 132f",
                            "private const val BRAND_BAND = 0f", path)
    # New layout: brand is a conditional header before the lyrics passage.
    end = "    // ── The passage ─"
    if value.count(end) != 1:
        raise SystemExit("New lyrics passage anchor changed; refusing patch")
    head, tail = value.split(marker, 1)
    removed, rest = tail.split(end, 1)
    required = ("if (showLogo)", "drawLogo(canvas, context,", "canvas.drawText(BRAND")
    if not all(token in removed for token in required):
        raise SystemExit("New lyrics header logo did not match reviewed layout")
    value = head + "    // No visual watermark on shared lyrics.\n" + end + rest
    return replace_once(value, "val headTop = if (showLogo) HEADER_BOTTOM + GAP_ABOVE_BODY else FOOTER_PAD",
                        "val headTop = FOOTER_PAD", path)


def home(value, path):
    old = """            Wordmark(
                logoHeight = logoHeight,
                fontSize = style.fontSize * MUSIC_TO_FONT,
                color = MaterialTheme.colorScheme.onBackground,
                gap = 2.dp,
                modifier = Modifier.padding(bottom = 14.dp),
            )"""
    new = """            Text(
                text = "Music",
                style = style,
                color = MaterialTheme.colorScheme.onBackground,
                maxLines = 1,
                modifier = Modifier.padding(bottom = 14.dp),
            )"""
    return replace_once(value, old, new, path)

def settings(value, path):
    value = replace_once(value, '"Support Zenith"', '"Support upstream developer"', path)
    return replace_once(value, '"Zenith $version"', '"brrMusic $version"', path)
    # Preserve actual legacy Music/Zenith storage paths to avoid orphaning downloads.

def replay_poster(value, path):
    # Match the two specific poster headers, independently of source branding
    # and whether the logo renderer uses the old inline or new multiline call.
    # Other poster art and logo calls are deliberately left untouched.
    for width, baseline in (("w", "150"), ("POSTER_W", "132")):
        word = re.compile(
            rf'(?m)^    canvas\.drawText\("(?:Zenith|Music)", {width} - MARGIN, {baseline}f, brand\)$'
        )
        matches = list(word.finditer(value))
        if len(matches) != 1:
            raise SystemExit(f"Replay poster: expected one {width} brand heading, got {len(matches)}")
        match = matches[0]
        tail = value[match.end():]
        # A new version may include a short explanatory comment and a word
        # measurement local. Only remove a verified brand logo call.
        logo = re.compile(
            r'\n(?:    //[^\n]*\n)*'
            r'(?:    val wordWidth = brand\.measureText\("(?:Zenith|Music)"\)\n)?'
            r'    drawLogo\(\s*canvas,\s*context,\s*'
            + re.escape(width) +
            r' - MARGIN - (?:brand\.measureText\("(?:Zenith|Music)"\)|wordWidth) - LOGO_GAP,\s*'
            r'\d+f(?:,\s*width\s*=\s*\d+f,\s*height\s*=\s*\d+f,?)?\s*\)'
        )
        call = logo.match(tail)
        if call is None:
            raise SystemExit(f"Replay poster: unrecognized {width} brand logo layout")
        value = (value[:match.start()] +
                 f'    canvas.drawText("brrMusic", {width} - MARGIN, {baseline}f, brand)' +
                 tail[call.end():])
    return value


def lyrics_share(value, path):
    return replace_once(value, 'LYRICS_FILE_PREFIX = "zenith-lyrics"',
                        'LYRICS_FILE_PREFIX = "lyrics"', path)

def replay_share(value, path):
    value = replace_once(value, 'prefix: String = "zenith-replay"',
                         'prefix: String = "brrmusic-replay"', path)
    old = '"' + '$' + '{Environment.DIRECTORY_PICTURES}/Zenith"'
    new = '"' + '$' + '{Environment.DIRECTORY_PICTURES}/brrMusic"'
    return replace_once(value, old, new, path)

def main():
    if not config_enabled():
        print("brrMusic branding disabled; upstream visuals remain unchanged.")
        return
    for rel in (
        "app/src/main/res/values/strings.xml",
        "app/src/main/res/values-in/strings.xml",
        "app/src/main/res/values-ko/strings.xml",
        "sharedUi/src/commonMain/composeResources/values/strings.xml",
        "sharedUi/src/commonMain/composeResources/values-id/strings.xml",
        "sharedUi/src/commonMain/composeResources/values-ko/strings.xml",
    ):
        edit(rel, xml_text, allow_unchanged=True)
    edit("app/src/main/java/com/music/zenith/ui/player/LyricsShareCard.kt", lyrics_card)
    edit("app/src/main/java/com/music/zenith/ui/player/AndroidLyricsShareSheet.kt", lyrics_share)
    edit("app/src/main/java/com/music/zenith/ui/replay/ReplayPoster.kt", replay_poster)
    edit("app/src/main/java/com/music/zenith/ui/replay/ReplayShareSheet.kt", replay_share)
    edit("app/src/main/java/com/music/zenith/ui/screens/SettingsSheet.kt", settings)
    edit("sharedUi/src/jvmSharedMain/kotlin/com/music/zenith/ui/screens/HomeScreen.kt", home)
    print("Brand-only overlay complete; Spatial Audio source unmodified.")

if __name__ == "__main__":
    main()
