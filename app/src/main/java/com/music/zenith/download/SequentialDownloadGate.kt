package com.music.zenith.download

import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

/** A process-wide slot, shared by service and worker entry points. */
internal class SequentialDownloadGate {
    private val permit = Semaphore(1)
    suspend fun <T> run(block: suspend () -> T): T = permit.withPermit { block() }
}
