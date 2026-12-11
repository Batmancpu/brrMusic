#!/usr/bin/env python3
"""Fail closed on package, version, launcher or storage permission drift."""
import os
from pathlib import Path
from xml.etree import ElementTree as ET

A = "{http://schemas.android.com/apk/res/android}"
blocked = {"android.permission.READ_MEDIA_AUDIO", "android.permission.READ_EXTERNAL_STORAGE",
           "android.permission.WRITE_EXTERNAL_STORAGE", "android.permission.MANAGE_EXTERNAL_STORAGE",
           "android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO"}
def check(path):
    root = ET.parse(path).getroot()
    if root.get("package") != "com.spotify.music":
        raise SystemExit(f"Wrong merged application ID: {path}")
    if root.get(A+"versionCode") != os.environ["FC_VERSION_CODE"] or root.get(A+"versionName") != os.environ["FC_VERSION_NAME"]:
        raise SystemExit(f"Wrong merged production version: {path}")
    perms = {node.get(A+"name") for node in root if node.tag.startswith("uses-permission")}
    if perms & blocked:
        raise SystemExit(f"Broad storage permission in {path}: {sorted(perms & blocked)}")
    app = root.find("application")
    if app is None or app.get(A+"requestLegacyExternalStorage") == "true":
        raise SystemExit("Legacy external storage is enabled")
    aliases = {n.get(A+"name", "").rsplit(".", 1)[-1] for n in app.findall("activity-alias")}
    expected = {"LauncherDefault","LauncherLightGlass","LauncherDarkGlass","LauncherGoldGlass","LauncherRedGlass","LauncherSilverGlass"}
    # Existing light alias is LauncherGlass or LauncherLiquidGlass depending on upstream.
    if not ({"LauncherDefault","LauncherDarkGlass","LauncherGoldGlass","LauncherRedGlass","LauncherSilverGlass"} <= aliases and
            any("Glass" in n and n not in expected - {"LauncherLightGlass"} for n in aliases)):
        raise SystemExit(f"Missing approved launcher aliases: {sorted(aliases)}")
    print(f"Merged manifest verified: {path}")

if __name__ == "__main__":
    base = Path("app/build/intermediates")
    paths = [p for p in base.rglob("AndroidManifest.xml") if
             "prodRelease" in p.parts and ("merged_manifest" in p.parts or "merged_manifests" in p.parts)]
    if not paths:
        raise SystemExit("No merged production manifest was produced")
    for p in paths:
        check(p)
