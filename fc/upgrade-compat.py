#!/usr/bin/env python3
"""Keep existing downloads recoverable when the SAF grant has been revoked."""
from pathlib import Path

ROOT = Path("app/src/main/java/com/music/zenith")

def once(path, old, new):
    p = ROOT / path
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit(f"Upgrade guard: {path}: expected one anchor: {old[:80]!r}")
    p.write_text(s.replace(old, new, 1))

# The restored storage layer already protects savedUri() and delete() from lost
# tree permissions. Playback recovery used to bypass that check.
once("playback/PlaybackService.kt",
     "        Downloads.forgetMissing(mediaId)\n",
     "        // A revoked tree grant is not proof that the download was deleted.\n"
     "        if (uri != null && com.music.zenith.download.DownloadStore.hasLostFolderGrant(this, uri)) {\n"
     "            TrackLog.w(\"Zenith\", \"Download folder permission required; retaining the saved record\", about = mediaId)\n"
     "            return false\n"
     "        }\n"
     "        Downloads.forgetMissing(mediaId)\n")

# Keep published app preference and download serialization identities unchanged.
for relative, anchors in {
    "data/settings/AppSettings.kt": [
        'getSharedPreferences("bitchord_settings",', 'KEY_DOWNLOAD_FOLDER_URI = "download_folder_uri"',
        'KEY_LOCAL_MUSIC_FOLDER_URI = "local_music_folder_uri"', 'KEY_SPATIAL_AUDIO_BY_TRACK = "spatial_audio_by_track"'],
    "download/Downloads.kt": [
        'getSharedPreferences("bitchord_settings",', 'KEY_SAVED = "downloaded_tracks"',
        'KEY_SAVED_METADATA = "downloaded_tracks_metadata"', 'KEY_SAVED_COLLECTIONS = "downloaded_collections"',
        'DownloadStore.hasLostFolderGrant(context, uri)'],
    "download/DownloadStore.kt": [
        'const val FOLDER = "brrMusic"', 'takePersistableUriPermission', 'persistedUriPermissions',
        'fun needsLegacyPermission(): Boolean = false'],
}.items():
    content = (ROOT / relative).read_text()
    for anchor in anchors:
        if anchor not in content:
            raise SystemExit(f"Upgrade identity missing in {relative}: {anchor}")
print("Existing preferences, download records and folder URI identity preserved; playback grant guard applied.")
