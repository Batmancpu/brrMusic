package com.music.zenith.download

import com.music.zenith.data.model.Song
import kotlinx.serialization.Serializable

/** Private restart journal, never included in shareable diagnostics. */
@Serializable
internal data class PendingSong(
    val sequence: Long,
    val videoId: String,
    val title: String,
    val artist: String,
    val durationText: String?,
    val albumName: String?,
    val thumbnailUrl: String?,
    val sourceQuality: String?,
    val sourceHiRes: Boolean,
    val from: String?,
    val cacheOnly: Boolean,
) {
    fun song() = Song(
        videoId = videoId, title = title, artist = artist, thumbnailUrl = thumbnailUrl,
        durationText = durationText, albumName = albumName,
        sourceQuality = sourceQuality, sourceHiRes = sourceHiRes,
    )

    companion object {
        fun of(sequence: Long, song: Song, from: String?, cacheOnly: Boolean) = PendingSong(
            sequence, song.videoId, song.title, song.artist, song.durationText,
            song.albumName, song.thumbnailUrl, song.sourceQuality, song.sourceHiRes, from, cacheOnly,
        )
    }
}
