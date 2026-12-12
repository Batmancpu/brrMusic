package com.music.zenith.ui.player

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** Saklar "Swift animation"; nilainya diisi pengaturan aplikasi. */
object SwiftAnimationState {
    var enabled by mutableStateOf(true)

    /** Animasinya ada di modul privat; tanpa modul itu saklarnya tidak ditampilkan. */
    val available: Boolean get() = AppleMotionEngines.current != null
}