set -euo pipefail
git fetch --no-tags origin d3f001e1536a9efe6d0f552fdf36f8b4bb3626c8 548308534bf1272e8b3ef87ce8daf9369353697b
git diff --binary d3f001e1536a9efe6d0f552fdf36f8b4bb3626c8 548308534bf1272e8b3ef87ce8daf9369353697b -- 'app/src/main/AndroidManifest.xml' 'app/src/main/java/com/music/zenith/MainActivity.kt' 'app/src/main/java/com/music/zenith/data/LocalMediaRepository.kt' 'app/src/main/java/com/music/zenith/data/settings/AppSettings.kt' 'app/src/main/java/com/music/zenith/download/DownloadStore.kt' 'app/src/main/java/com/music/zenith/download/Downloads.kt' 'app/src/main/java/com/music/zenith/ui/components/DownloadManagerSheet.kt' 'app/src/main/java/com/music/zenith/ui/screens/LocalFolder.kt' 'app/src/main/java/com/music/zenith/ui/screens/SettingsSheet.kt' 'app/src/main/res/values/strings.xml' 'app/src/test/java/com/music/zenith/DownloadStoreTest.kt' > /tmp/fc-storage.patch
git apply --3way /tmp/fc-storage.patch
git diff --check HEAD
