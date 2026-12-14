package com.music.zenith.ui.components

import android.content.Context
import android.content.ContextWrapper
import android.graphics.Matrix
import android.view.TextureView
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.LifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.VideoSize
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.RawResourceDataSource
import androidx.media3.exoplayer.ExoPlayer
import kotlin.math.max

/** Nama berkas raw (res/raw) yang menyimpan klip loop sebuah mix, atau null bila tidak ada. */
private fun mixClipName(title: String): String? = when (title.trim().lowercase()) {
    "new music mix" -> "new_music_mix"
    "heavy rotation mix" -> "heavy_rotation_mix"
    else -> null
}

private fun Context.lifecycleOwner(): LifecycleOwner? {
    var current: Context = this
    while (current !is LifecycleOwner && current is ContextWrapper) current = current.baseContext
    return current as? LifecycleOwner
}

/** Memenuhi tampilan dengan klip, dipotong di tengah (seperti ContentScale.Crop). */
private fun fillCrop(view: TextureView, size: VideoSize) {
    val width = view.width.toFloat()
    val height = view.height.toFloat()
    if (width <= 0f || height <= 0f || size.width <= 0 || size.height <= 0) return
    val videoWidth = size.width * size.pixelWidthHeightRatio
    val scale = max(width / videoWidth, height / size.height)
    view.setTransform(
        Matrix().apply {
            setScale(videoWidth * scale / width, size.height * scale / height, width / 2f, height / 2f)
        },
    )
}

/**
 * Memutar klip mp4 sebuah mix tanpa suara dan berulang. Mengembalikan false bila
 * berkas klipnya tidak ada di res/raw, supaya pemanggil memakai latar cairan.
 */
@androidx.annotation.OptIn(UnstableApi::class)
@Composable
fun MixLoopVideo(title: String, playing: Boolean, modifier: Modifier): Boolean {
    val context = LocalContext.current
    val resId = remember(title) {
        mixClipName(title)?.let { context.resources.getIdentifier(it, "raw", context.packageName) } ?: 0
    }
    if (resId == 0) return false

    val player = remember(resId) {
        ExoPlayer.Builder(context.applicationContext).build().apply {
            volume = 0f
            repeatMode = Player.REPEAT_MODE_ONE
            setMediaItem(MediaItem.fromUri(RawResourceDataSource.buildRawResourceUri(resId)))
            prepare()
        }
    }
    DisposableEffect(player) { onDispose { player.release() } }

    var started by remember { mutableStateOf(true) }
    DisposableEffect(context) {
        val owner = context.lifecycleOwner()
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) started = false
            if (event == Lifecycle.Event.ON_START) started = true
        }
        owner?.lifecycle?.addObserver(observer)
        onDispose { owner?.lifecycle?.removeObserver(observer) }
    }
    SideEffect { player.playWhenReady = playing && started }

    key(player) {
        AndroidView(
            factory = { ctx ->
                TextureView(ctx).also { view ->
                    player.setVideoTextureView(view)
                    view.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> fillCrop(view, player.videoSize) }
                    player.addListener(
                        object : Player.Listener {
                            override fun onVideoSizeChanged(videoSize: VideoSize) = fillCrop(view, videoSize)
                        },
                    )
                }
            },
            modifier = modifier,
        )
    }
    return true
}