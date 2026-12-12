package com.music.zenith.download

import android.content.Context
import android.net.Uri
import android.media.MediaExtractor
import android.media.MediaFormat
import android.provider.DocumentsContract
import com.music.zenith.data.DebugLog as Log
import com.music.zenith.data.settings.AppSettings
import com.music.zenith.data.model.Song
import java.io.File
import java.io.OutputStream
import java.util.Locale

/** Download naming and storage inside the user-selected brrMusic directory. */
object DownloadStore {

    private const val TAG = "Zenith"

    /** The subfolder of Music that everything lands in. */
    const val FOLDER = "brrMusic"

    internal fun isAppFolder(name: String): Boolean = name == FOLDER

    /** Legacy broad write permission is no longer needed. */
    fun needsLegacyPermission(): Boolean = false

    // ---- Naming -------------------------------------------------------------

    /**
     * What the file is called: `Artist - Title.ext`.
     *
     * Artist first because a Music folder is sorted by name and nothing
     * else — no tags to group by — so leading with the artist is the only thing
     * that puts an album back together in the listing.
     */
    fun fileNameFor(song: Song, extension: String): String {
        val artist = sanitise(song.artist)
        val title = sanitise(song.title)
        val stem = when {
            artist.isEmpty() -> title
            title.isEmpty() -> artist
            else -> "$artist - $title"
        }.ifEmpty { song.videoId }
        return "${stem.take(MAX_STEM_CHARS).trimEnd()}.$extension"
    }

    /**
     * Everything a FAT32 volume, the media store or a shell would each object
     * to for its own reasons, plus the whitespace that survives them.
     */
    private fun sanitise(raw: String): String = raw
        .replace(ILLEGAL, " ")
        .replace(WHITESPACE, " ")
        .trim()
        .trim('.')

    private val ILLEGAL = Regex("""[\\/:*?"<>|\x00-\x1F]""")
    private val WHITESPACE = Regex("""\s+""")

    /** Long enough for anything real, short of the 255-byte filename ceiling. */
    private const val MAX_STEM_CHARS = 120

    /** What a file of some codec is called and what the store is told it is. */
    class Storable(val extension: String, val mimeType: String)

    /**
     * How to file a track of [codec], or null if this device won't have it.
     *
     * A source that can serve lossless does not thereby serve something Android
     * will keep: the media store's audio collection accepts a closed list of
     * MIME types, and one it doesn't recognise is refused outright at [begin] —
     * which is a download that cannot start rather than one that sounds worse
     * than hoped.
     *
     * Only asked of manifests now, whose segments [ManifestFile] joins into one
     * of these. A plain file is named for what its opening bytes are — see
     * [Downloader.Container] — because a codec label alone can't tell raw ADTS
     * from AAC-in-MP4, and this table used to send every addon `aac` and `mp3`
     * to YouTube for want of an entry.
     *
     * Kept as a table rather than derived from the codec string because two of
     * these are not the identity mapping they look like. WAV's registered type
     * is `audio/x-wav` on Android, and ALAC ships inside an MP4 container, so an
     * ALAC file is an `.m4a` as far as both the store and [Mp4Tagger] are
     * concerned — the tagger works on the box tree and never asks what the
     * samples inside are.
     */
    fun storable(codec: String?): Storable? = when (codec?.lowercase(Locale.ROOT)?.trim()) {
        "flac", "x-flac" -> Storable("flac", "audio/flac")
        "wav", "x-wav", "wave" -> Storable("wav", "audio/x-wav")
        "alac", "m4a", "mp4", "eac3-joc", "ec3-joc", "dolby-atmos" -> Storable("m4a", "audio/mp4")
        else -> null
    }

    // ---- Lookup -------------------------------------------------------------

    /**
     * The uri of a file already saved under this name, or null.
     *
     * Worth asking before every download because the media store does not
     * refuse a duplicate — it silently renames it to `… (1)`, and a user who
     * taps download twice gets two copies rather than being told they already
     * have one.
     */
    fun existing(context: Context, name: String): Uri? =
        destination(context)?.let { treeChild(context, it, name, false) }

    /**
     * Whether [uri] still names a file that is there.
     *
     * The record of what has been downloaded is kept by this app, but the files
     * are not this app's to keep: they sit in a folder built for the user to
     * manage, and one deleted from a file manager leaves the record behind
     * claiming a download that no longer exists. Cheap to ask, and the answer
     * is what stops the menu offering to delete nothing.
     */
    fun exists(context: Context, uri: Uri): Boolean = runCatching {
        if (uri.scheme == "file") return uri.path?.let { File(it).let { f -> f.isFile && f.canRead() && f.length() > 0L } } == true
        context.contentResolver.openFileDescriptor(uri, "r")?.use { it.statSize != 0L } == true
    }.getOrDefault(false)

    // Content providers may report an absent file for a revoked grant, offline
    // volume or transient provider failure. Do not prune those records on a read error.
    fun confirmedMissing(uri: Uri): Boolean = runCatching {
        if (uri.scheme != "file") return@runCatching false
        val file = uri.path?.let(::File) ?: return@runCatching false
        val parent = file.parentFile ?: return@runCatching false
        parent.isDirectory && parent.canRead() && !file.exists()
    }.getOrDefault(false)

    private fun audioMimes(context: Context, uri: Uri): List<String> {
        val extractor = MediaExtractor()
        return try {
            extractor.setDataSource(context, uri, null)
            (0 until extractor.trackCount).mapNotNull {
                extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)
            }
        } catch (_: Exception) {
            emptyList()
        } finally {
            extractor.release()
        }
    }

    fun verifiedLossless(context: Context, uri: Uri): Boolean =
        audioMimes(context, uri).any { it in setOf("audio/flac", "audio/alac", "audio/raw", "audio/wav", "audio/x-wav") }

    fun delete(context: Context, uri: Uri): Boolean = runCatching {
        if (uri.scheme == "content" && DocumentsContract.isDocumentUri(context, uri)) {
            DocumentsContract.deleteDocument(context.contentResolver, uri)
        } else if (uri.scheme == "file") {
            uri.path?.let { path ->
                val file = File(path)
                if (file.name == "playlist.m3u8" && file.parentFile?.parentFile?.name == "offline-hls") {
                    file.parentFile?.deleteRecursively() == true
                } else file.delete()
            } == true
        } else {
            context.contentResolver.delete(uri, null, null) > 0
        }
    }.onFailure { Log.w(TAG, "could not delete $uri: ${it.message}") }.getOrDefault(false)

    // ---- Writing ------------------------------------------------------------

    /**
     * Download and tag in a private staging file, then publish to the chosen
     * folder. Providers need not support random-access writes for tagging.
     */
    class Pending internal constructor(
        private val context: Context,
        private val folder: Uri,
        val name: String,
        private val mimeType: String,
        private val part: File,
    ) {
        private var published: Uri? = null
        val tagUri: Uri get() = Uri.fromFile(part)

        fun openStream(): OutputStream = part.outputStream()

        /** Validate real bytes before publication, not the provider's claimed filename. */
        fun validate(extension: String) {
            check(part.length() > 0L) { "Downloaded file is empty" }
            if (extension.lowercase(Locale.ROOT) !in setOf("flac", "m4a", "webm", "mp3", "aac", "wav", "ogg", "opus")) return
            check(audioMimes(context, tagUri).any { it.startsWith("audio/") }) {
                "Downloaded file has no readable audio track"
            }
        }

        fun commit(): Uri {
            val resolver = context.contentResolver
            val created = DocumentsContract.createDocument(resolver, folder, mimeType, name)
                ?: error("Could not create $name in the brrMusic folder")
            published = created
            try {
                val sink = resolver.openOutputStream(created, "w") ?: error("Could not write $name")
                val expected = part.length()
                check(expected > 0L) { "Downloaded file is empty" }
                val copied = sink.use { output -> part.inputStream().use { it.copyTo(output) } }
                check(copied == expected) { "Download copy is incomplete" }
                check(DownloadStore.exists(context, created)) { "Published file cannot be read" }
                part.delete()
                return created
            } catch (failure: Throwable) {
                abort()
                throw failure
            }
        }

        fun abort() {
            part.delete()
            published?.let { DownloadStore.delete(context, it) }
            published = null
        }
    }

    fun begin(context: Context, name: String, mimeType: String): Pending {
        val folder = destination(context) ?: error("Choose the brrMusic download folder in Settings")
        val part = File.createTempFile("brr-download-", ".part", context.cacheDir)
        return Pending(context, folder, name, mimeType, part)
    }

    /** The original tree URI is the grant; a child document is not a new grant. */
    private fun selectedTree(context: Context, writable: Boolean = true): Uri? {
        val raw = AppSettings.downloadFolderUri.value
        if (raw.isBlank()) return null
        val tree = Uri.parse(raw)
        return tree.takeIf { hasGrant(context, it, writable) }
    }

    private fun hasGrant(context: Context, tree: Uri, writable: Boolean = true): Boolean = runCatching {
        context.contentResolver.persistedUriPermissions.any {
            it.uri == tree && it.isReadPermission && (!writable || it.isWritePermission)
        }
    }.getOrDefault(false)

    private fun treeRoot(tree: Uri): Uri =
        DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))

    private fun displayName(context: Context, document: Uri): String? =
        context.contentResolver.query(document, arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME),
            null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }

    private fun resolveFolder(context: Context, tree: Uri, create: Boolean, writable: Boolean = true): Uri? {
        val root = treeRoot(tree)
        val name = displayName(context, root) ?: return null
        if (isAppFolder(name)) return root.takeIf { !writable || canCreateChildren(context, it) }
        treeChild(context, root, FOLDER, true)?.let { return it.takeIf { child -> !writable || canCreateChildren(context, child) } }
        if (!create) return null
        return DocumentsContract.createDocument(context.contentResolver, root,
            DocumentsContract.Document.MIME_TYPE_DIR, FOLDER)?.takeIf { displayName(context, it)?.let(::isAppFolder) == true && canCreateChildren(context, it) }
    }

    private fun canCreateChildren(context: Context, document: Uri): Boolean =
        context.contentResolver.query(document, arrayOf(DocumentsContract.Document.COLUMN_FLAGS),
            null, null, null)?.use {
            it.moveToFirst() && (it.getInt(0) and DocumentsContract.Document.FLAG_DIR_SUPPORTS_CREATE) != 0
        } == true

    fun destination(context: Context): Uri? = runCatching {
        selectedTree(context)?.let { resolveFolder(context, it, false) }
    }.getOrNull()

    /** Reading remains available when the provider has revoked only write access. */
    fun readDestination(context: Context): Uri? = runCatching {
        selectedTree(context, writable = false)?.let { resolveFolder(context, it, false, writable = false) }
    }.getOrNull()

    /** Persist one selection only after its named directory is usable. */
    @Synchronized
    fun selectFolder(context: Context, tree: Uri): Boolean {
        val resolver = context.contentResolver
        val flags = android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or
            android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        val previous = listOf(AppSettings.downloadFolderUri.value, AppSettings.localMusicFolderUri.value)
            .filter { it.isNotBlank() }.map(Uri::parse).distinct()
        if (Downloads.isSongRunning()) return false
        val alreadyGranted = hasGrant(context, tree)
        val success = runCatching {
            resolver.takePersistableUriPermission(tree, flags)
            check(resolveFolder(context, tree, true) != null)
        }.isSuccess
        if (!success) {
            if (!alreadyGranted && tree !in previous) runCatching { resolver.releasePersistableUriPermission(tree, flags) }
            return false
        }
        AppSettings.setDownloadFolderUri(tree.toString())
        AppSettings.setLocalMusicFolderUri("")
        Downloads.clearUnavailable()
        com.music.zenith.data.AppDiagnostics.record(com.music.zenith.data.AppDiagnostics.Event.STORAGE_GRANTED)
        previous.filter { it != tree }.forEach { old ->
            resolver.persistedUriPermissions.firstOrNull { it.uri == old }?.let { grant ->
                val oldFlags = (if (grant.isReadPermission) android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION else 0) or
                    (if (grant.isWritePermission) android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION else 0)
                runCatching { resolver.releasePersistableUriPermission(old, oldFlags) }
            }
        }
        Downloads.resumePending(context)
        return true
    }

    /** A failed read after a grant is lost must not erase the download record. */
    fun hasLostFolderGrant(context: Context, uri: Uri): Boolean = runCatching {
        DocumentsContract.isTreeUri(uri) && !context.contentResolver.persistedUriPermissions.any {
            it.isReadPermission && it.uri.authority == uri.authority &&
                DocumentsContract.getTreeDocumentId(it.uri) == DocumentsContract.getTreeDocumentId(uri)
        }
    }.getOrDefault(false)

    private fun treeChild(context: Context, parent: Uri, name: String, directory: Boolean): Uri? {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(parent, DocumentsContract.getDocumentId(parent))
        return context.contentResolver.query(children, arrayOf(
            DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME,
            DocumentsContract.Document.COLUMN_MIME_TYPE,
        ), null, null, null)?.use { cursor ->
            while (cursor.moveToNext()) {
                if (cursor.getString(1) == name &&
                    (cursor.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR) == directory) {
                    return@use DocumentsContract.buildDocumentUriUsingTree(parent, cursor.getString(0))
                }
            }
            null
        }
    }

}
