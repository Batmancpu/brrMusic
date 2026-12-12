package com.music.zenith.download

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SequentialDownloadGateTest {
    @Test fun allEntryPointsShareOneSlot() = runTest {
        val gate = SequentialDownloadGate()
        var active = 0
        var peak = 0
        val finished = mutableListOf<Int>()
        val jobs = (0 until 100).map { id ->
            launch {
                gate.run {
                    active++
                    peak = maxOf(peak, active)
                    delay(10)
                    active--
                    finished.add(id)
                }
            }
        }
        jobs.forEach { it.join() }
        assertEquals(1, peak)
        assertEquals(100, finished.size)
    }

    @Test fun cancellingActiveWorkReleasesSlotButNotBeforeCleanup() = runTest {
        val gate = SequentialDownloadGate()
        val started = CompletableDeferred<Unit>()
        var cleaned = false
        val first = launch {
            gate.run {
                try {
                    started.complete(Unit)
                    delay(10000)
                } finally {
                    cleaned = true
                }
            }
        }
        started.await()
        var secondStarted = false
        val second = launch {
            gate.run {
                assertTrue(cleaned)
                secondStarted = true
            }
        }
        assertFalse(secondStarted)
        first.cancelAndJoin()
        second.join()
        assertTrue(secondStarted)
    }
}
