package com.music.zenith

import com.music.zenith.data.AppDiagnostics
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AppDiagnosticsTest {
    @Test fun acceptsOnlyClosedEventSchema() {
        val value = AppDiagnostics.parse("1000|PLAYBACK_ERROR|2005")
        assertEquals(AppDiagnostics.Event.PLAYBACK_ERROR, value?.event)
        assertEquals(2005, value?.code)
        assertEquals(1000L, value?.at)
    }
    @Test fun rejectsPrivateAndMalformedData() {
        listOf(
            "1000|https://example.invalid/token|2",
            "1000|PLAYBACK_ERROR|secret-token",
            "1000|PLAYBACK_ERROR|1|person@example.invalid",
            "1000|TRACK_WARNING|Bearer password",
            "1000|TRACK_WARNING|cookie=abc",
            "1000|DOWNLOAD_START|file:///private/song",
            "1000|UNKNOWN|1",
            "bad|CRASH|0"
        ).forEach { assertNull(AppDiagnostics.parse(it)) }
    }
}
