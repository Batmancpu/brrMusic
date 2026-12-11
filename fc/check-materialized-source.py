#!/usr/bin/env python3
from pathlib import Path
root = Path("app/src/main/java/com/music/zenith")
def require(path, *anchors):
    s = Path(path).read_text()
    for anchor in anchors:
        if anchor not in s:
            raise SystemExit(f"Required brrMusic source contract missing in {path}: {anchor}")
require("app/build.gradle.kts", 'applicationId = "com.spotify.music"', 'brrMusic-', 'GITHUB_REPOSITORY')
require("build.gradle.kts", 'System.getenv("FC_VERSION_CODE")', 'System.getenv("FC_VERSION_NAME")')
require(root/"download/DownloadStore.kt", 'const val FOLDER = "brrMusic"', 'takePersistableUriPermission', 'persistedUriPermissions', 'fun needsLegacyPermission(): Boolean = false')
require(root/"download/Downloads.kt", 'getSharedPreferences("bitchord_settings",', 'KEY_SAVED = "downloaded_tracks"', 'KEY_SAVED_METADATA = "downloaded_tracks_metadata"', 'KEY_SAVED_COLLECTIONS = "downloaded_collections"', 'DownloadStore.hasLostFolderGrant(context, uri)')
require(root/"data/settings/AppSettings.kt", 'getSharedPreferences("bitchord_settings",', 'KEY_DOWNLOAD_FOLDER_URI = "download_folder_uri"', 'KEY_LOCAL_MUSIC_FOLDER_URI = "local_music_folder_uri"', 'KEY_SPATIAL_AUDIO_BY_TRACK = "spatial_audio_by_track"')
require(root/"playback/PlaybackService.kt", 'DownloadStore.hasLostFolderGrant(this, uri)')
assert list(root.rglob("*Spatial*kt")), "Spatial Audio implementation missing"
allowed = {"brrmusic-main-release.yml", "telegram-notify.yml"}
actual = {p.name for p in Path(".github/workflows").iterdir() if p.suffix in {".yaml",".yml"}}
assert actual == allowed, f"Unexpected workflow set: {actual}"
print("Materialized identity, storage, audio and workflow contracts verified")
