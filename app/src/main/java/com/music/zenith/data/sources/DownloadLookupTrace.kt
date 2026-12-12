package com.music.zenith.data.sources

import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.AbstractCoroutineContextElement
import kotlin.coroutines.CoroutineContext

/** Carries only a technical incomplete-result flag across a single download lookup. */
internal class DownloadLookupTrace : AbstractCoroutineContextElement(Key) {
    companion object Key : CoroutineContext.Key<DownloadLookupTrace>
    private val incomplete = AtomicBoolean(false)
    fun markIncomplete() { incomplete.set(true) }
    fun wasIncomplete(): Boolean = incomplete.get()
}
