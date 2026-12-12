package com.music.zenith.data

import android.app.ActivityManager
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.PowerManager
import android.util.AtomicFile
import com.music.zenith.BuildConfig
import com.music.zenith.data.settings.AppSettings
import com.music.zenith.data.sources.SourceRegistry
import com.music.zenith.download.DownloadState
import com.music.zenith.download.DownloadStore
import com.music.zenith.download.Downloads
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Shareable diagnostics have a deliberately closed schema. No raw log messages,
 * exception messages, URLs, request data, file names or identifiers enter it.
 * The existing per-track logger is separate and is never dumped into this report.
 */
object AppDiagnostics {
    enum class Event {
        APP_START, PLAYBACK_ERROR, LOCAL_FALLBACK, PLAYBACK_STOPPED,
        DOWNLOAD_START, DOWNLOAD_DONE, DOWNLOAD_FAILED, DOWNLOAD_CANCELLED,
        SOURCE_LOOKUP_TIMEOUT, SOURCE_FALLBACK, SOURCE_RETRY, SYNC_START,
        SYNC_DONE, STORAGE_GRANTED, STORAGE_UNAVAILABLE, CRASH,
        SHARED_WARNING, SHARED_ERROR, TRACK_WARNING, TRACK_ERROR
    }

    internal data class Entry(val at: Long, val event: Event, val code: Int)
    private const val MAX_EVENTS = 4000
    private const val RETENTION_MS = 7L * 24 * 60 * 60 * 1000
    private const val MAX_EXPORT_CHARS = 500_000
    private val lock = Any()
    private val ioLock = Any()
    private val entries = ArrayDeque<Entry>()
    private val executor = Executors.newSingleThreadScheduledExecutor { task ->
        Thread(task, "brr-diagnostics").apply { isDaemon = true }
    }
    @Volatile private var file: AtomicFile? = null
    private var dirty = false
    private var dropped = 0L

    fun init(context: Context) {
        synchronized(lock) {
            if (file != null) return
            file = AtomicFile(File(context.filesDir, "brr-diagnostics-v1.txt"))
        }
        executor.execute {
            synchronized(ioLock) {
                val previous = runCatching {
                    file?.openRead()?.bufferedReader()?.useLines { lines ->
                        lines.take(MAX_EVENTS).mapNotNull(::parse).toList()
                    }.orEmpty()
                }.getOrDefault(emptyList())
                synchronized(lock) {
                    val merged = (previous + entries).sortedBy { it.at }.takeLast(MAX_EVENTS)
                    entries.clear()
                    entries.addAll(merged)
                    prune(System.currentTimeMillis())
                }
            }
        }
        executor.scheduleWithFixedDelay({ runCatching { flush() } }, 5, 5, TimeUnit.SECONDS)
        record(Event.APP_START)
    }

    fun record(event: Event, code: Int = 0) {
        val now = System.currentTimeMillis()
        synchronized(lock) {
            prune(now)
            if (entries.size >= MAX_EVENTS) {
                entries.removeFirst()
                dropped++
            }
            entries.addLast(Entry(now, event, code))
            dirty = true
        }
    }

    // Only enum names and integers survive parsing, including data recovered
    // after a crash or a corrupt file. Never echo a raw line from storage.
    internal fun parse(line: String): Entry? {
        val parts = line.split('|')
        if (parts.size != 3) return null
        val at = parts[0].toLongOrNull() ?: return null
        val kind = Event.entries.firstOrNull { it.name == parts[1] } ?: return null
        val code = parts[2].toIntOrNull() ?: return null
        return Entry(at, kind, code)
    }

    private fun prune(now: Long) {
        while (entries.firstOrNull()?.let { it.at < now - RETENTION_MS } == true) {
            entries.removeFirst()
            dropped++
        }
    }

    fun flush() {
        synchronized(ioLock) {
            val target = file ?: return
            val snapshot = synchronized(lock) {
                if (!dirty) return
                prune(System.currentTimeMillis())
                dirty = false
                entries.toList()
            }
            val output = try { target.startWrite() } catch (_: Exception) {
                synchronized(lock) { dirty = true }
                return
            }
            try {
                val data = snapshot.joinToString("\n") { "${it.at}|${it.event.name}|${it.code}" }
                output.write(data.toByteArray(Charsets.UTF_8))
                target.finishWrite(output)
            } catch (_: Exception) {
                target.failWrite(output)
                synchronized(lock) { dirty = true }
            }
        }
    }

    suspend fun report(context: Context): String = withContext(Dispatchers.IO) {
        val app = context.applicationContext
        val state = Downloads.active.value.values
        val saved = Downloads.saved.value.values
        val manager = app.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
        val memory = ActivityManager.MemoryInfo().also { manager?.getMemoryInfo(it) }
        val power = app.getSystemService(Context.POWER_SERVICE) as? PowerManager
        val network = app.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
        val capabilities = runCatching { network?.getNetworkCapabilities(network.activeNetwork) }.getOrNull()
        val grants = runCatching { app.contentResolver.persistedUriPermissions }.getOrDefault(emptyList())
        val folder = runCatching { DownloadStore.destination(app) != null }.getOrDefault(false)
        val (events, lost) = synchronized(lock) {
            prune(System.currentTimeMillis())
            entries.toList() to dropped
        }
        buildString {
            appendLine("BRRMUSIC DIAGNOSTIC REPORT — schema 1")
            appendLine("version=${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})")
            appendLine("android_sdk=${Build.VERSION.SDK_INT}")
            appendLine("processors=${Runtime.getRuntime().availableProcessors()}")
            appendLine("heap_used_bytes=${Runtime.getRuntime().totalMemory() - Runtime.getRuntime().freeMemory()}")
            appendLine("memory_available_bytes=${memory.availMem} low_memory=${memory.lowMemory}")
            appendLine("power_saver=${power?.isPowerSaveMode}")
            if (Build.VERSION.SDK_INT >= 29) appendLine("thermal_status=${power?.currentThermalStatus}")
            appendLine("network_validated=${capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)}")
            appendLine("network_wifi=${capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)}")
            appendLine("network_cellular=${capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)}")
            appendLine("private_storage_free_bytes=${app.filesDir.usableSpace}")
            appendLine("\n[STORAGE AND DOWNLOADS]")
            appendLine("folder_readable=${runCatching { DownloadStore.readDestination(app) != null }.getOrDefault(false)}")
            appendLine("folder_available=$folder read_grants=${grants.count { it.isReadPermission }} write_grants=${grants.count { it.isWritePermission }}")
            appendLine("saved_records=${saved.size} unique_files=${saved.distinct().size}")
            appendLine("content_records=${saved.count { it.startsWith("content:") }} file_records=${saved.count { it.startsWith("file:") }}")
            appendLine("downloaded_collections=${Downloads.collections.value.size}")
            appendLine("active_limit=1 running=${state.count { it is DownloadState.Running }} queued=${state.count { it is DownloadState.Queued }} failed=${state.count { it is DownloadState.Failed }}")
            appendLine("quality=${AppSettings.downloadQuality.value.name} fallback_policy=${AppSettings.downloadFallbackPolicy.value.name} wifi_only=${AppSettings.wifiOnlyDownloads.value}")
            appendLine("playlist_sync=${AppSettings.syncDownloadedPlaylists.value} liked_auto_download=${AppSettings.downloadLikedSongs.value}")
            appendLine("offline_likes=${OfflinePlaylists.liked.value.size} offline_playlists=${OfflinePlaylists.playlists.value.size}")
            appendLine("\n[SOURCES AND AUDIO]")
            appendLine("configured_sources=${SourceRegistry.configs.value.size} eligible_download_sources=${runCatching { SourceRegistry.activeForDownload().size }.getOrDefault(-1)}")
            appendLine("wifi_quality=${AppSettings.audioQualityWifi.value.name} cellular_quality=${AppSettings.audioQualityCellular.value.name}")
            appendLine("spatial_audio=${AppSettings.spatialAudio.value} equalizer=${AppSettings.equalizerEnabled.value} crossfade_seconds=${AppSettings.crossfadeSeconds.value}")
            appendLine("automix_performance=${AppSettings.automixPerformanceMode.value.name}")
            appendLine("signed_in=${runCatching { com.music.zenith.auth.SignedIn.state(app).value }.getOrNull()}")
            appendLine("audio_cache_bytes=${runCatching { com.music.zenith.playback.AudioCache.usedBytes() }.getOrDefault(-1L)} cache_limit_bytes=${AppSettings.audioCacheLimitBytes.value}")
            NerdStats.current.value?.let { stats ->
                appendLine("decoder_bitrate_kbps=${stats.bitrateKbps} sample_rate_hz=${stats.sampleRateHz} channels=${stats.channels} bit_depth=${stats.bitDepth}")
                appendLine("decoder_lossless=${stats.isLossless} decoder_dolby=${stats.isDolbyAtmos} measured_downgrade=${stats.downgraded}")
            }
            appendLine("\n[RECENT STRUCTURED EVENTS]")
            appendLine("retained=${events.size} omitted_by_retention_or_limit=$lost")
            events.forEach { appendLine("${it.at} ${it.event.name} code=${it.code}") }
            appendLine("\n[PRIVACY] Raw logs, URLs, credentials, emails, account IDs, song IDs and paths are not collected by this exporter.")
        }.let { if (it.length <= MAX_EXPORT_CHARS) it else it.take(MAX_EXPORT_CHARS - 80) + "\nReport truncated at size limit.\n" }
    }
}
