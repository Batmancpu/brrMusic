#!/usr/bin/env python3
"""Apply the permanent FC-owned Spatial Audio integration to an upstream checkout."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path.cwd()
OVERLAY = Path(__file__).resolve().parent
ASSETS = OVERLAY

def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")

def write(path: str, content: str) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

def replace_once(path: str, old: str, new: str) -> None:
    source = read(path)
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Spatial Audio patch stopped: {path} anchor count={count}, expected 1")
    write(path, source.replace(old, new, 1))

def insert_after(path: str, anchor: str, addition: str) -> None:
    replace_once(path, anchor, anchor + addition)

def replace_between(path: str, start: str, end: str, replacement: str) -> None:
    source = read(path)
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"Spatial Audio patch stopped: non-unique section anchors in {path}")
    a = source.index(start)
    b = source.index(end, a + len(start))
    if b <= a:
        raise SystemExit(f"Spatial Audio patch stopped: invalid section bounds in {path}")
    write(path, source[:a] + replacement + source[b:])

def copy_asset(name: str, destination: str) -> None:
    source = ASSETS / name
    if not source.is_file():
        raise SystemExit(f"Missing Spatial Audio asset: {source}")
    target = ROOT / destination
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)

# The reviewed base is an ancestor of the upstream tree being built.
source_sha = (OVERLAY / "source-commit").read_text(encoding="utf-8").strip()
if len(source_sha) != 40:
    raise SystemExit("source-commit must contain a full Git SHA")
subprocess.run(["git", "cat-file", "-e", f"{source_sha}^{{commit}}"], check=True)
subprocess.run(["git", "merge-base", "--is-ancestor", source_sha, "HEAD"], check=True)

# Never overwrite upstream changes to the processor without an explicit rebase.
processor_path = "app/src/main/java/com/music/zenith/playback/SpatialAudioProcessor.kt"
baseline_processor = subprocess.run(
    ["git", "show", f"{source_sha}:{processor_path}"],
    check=True,
    capture_output=True,
    text=True,
).stdout
current_processor = read(processor_path)
if current_processor != baseline_processor:
    # Upstream 2026-11-16 removed this one *unused* import. Reviewed against
    # c553552cfe1b03e74c74a2f0643c15b70da9349b: every other byte matches
    # the original reviewed processor. Keep strict protection against any
    # future functional or otherwise unreviewed changes.
    retired_import = "import com.music.zenith.playback.audio.FloatAudioProcessor\n"
    if (baseline_processor.count(retired_import) != 1 or
            current_processor != baseline_processor.replace(retired_import, "", 1)):
        raise SystemExit(
            "Upstream SpatialAudioProcessor.kt changed beyond the specifically "
            "reviewed unused-import removal; reconcile the FC adapter before building."
        )
    print("FC Spatial Audio: accepted reviewed upstream unused-import removal.")

# Use the reviewed stereo sampler and learner as complete source assets.
copy_asset("SpatialAudioLearning.kt", "app/src/main/java/com/music/zenith/playback/SpatialAudioLearning.kt")
copy_asset("SpatialAudioProcessor.kt", "app/src/main/java/com/music/zenith/playback/SpatialAudioProcessor.kt")
copy_asset("SpatialAudioLearningTest.kt", "app/src/test/java/com/music/zenith/playback/SpatialAudioLearningTest.kt")

APP = "app/src/main/java/com/music/zenith/data/settings/AppSettings.kt"
insert_after(
    APP,
    "import com.music.zenith.playback.EqualizerPreset\n",
    "import com.music.zenith.playback.SpatialAudioDecision\n"
    "import com.music.zenith.playback.SpatialAudioExample\n"
    "import com.music.zenith.playback.SpatialAudioFeedback\n"
    "import com.music.zenith.playback.SpatialAudioMode\n"
    "import com.music.zenith.playback.SpatialAudioPreference\n"
    "import com.music.zenith.playback.SpatialAudioProfile\n"
    "import com.music.zenith.playback.SpatialAudioTrackRecord\n"
    "import java.util.concurrent.Executors\n",
)
insert_after(
    APP,
    "object AppSettings {\n",
    "\n"
    "    // A serial worker keeps JSON/index work off Main and the real-time audio callback.\n"
    "    private val spatialAudioIoExecutor = Executors.newSingleThreadExecutor { task ->\n"
    "        Thread(task, \"SpatialAudioPrefs\").apply { isDaemon = true }\n"
    "    }\n",
)
insert_after(
    APP,
    "    val spatialAudioByTrack = MutableStateFlow<Map<String, Boolean>>(emptyMap())\n",
    "\n"
    "    val spatialAudioMode = MutableStateFlow(SpatialAudioMode.AUTO)\n"
    "    val spatialAudioTrackPreferences = MutableStateFlow<Map<String, SpatialAudioPreference>>(emptyMap())\n"
    "    val spatialAudioRecords = MutableStateFlow<Map<String, SpatialAudioTrackRecord>>(emptyMap())\n"
    "    val spatialAudioTrainingExamples = MutableStateFlow<List<SpatialAudioExample>>(emptyList())\n"
    "    val spatialAudioOnPhoneSpeaker = MutableStateFlow(false)\n"
    "    val spatialAudioLearningEnabled = MutableStateFlow(true)\n"
    "    val spatialAudioCurrentDecision = MutableStateFlow<SpatialAudioDecision?>(null)\n"
    "    val spatialAudioCurrentTrackId = MutableStateFlow(\"\")\n"
    "    val spatialAudioCurrentTrackTitle = MutableStateFlow(\"\")\n"
    "    val spatialAudioCurrentTrackArtist = MutableStateFlow(\"\")\n",
)
replace_once(
    APP,
    '            .putBoolean(KEY_SPATIAL_AUDIO, true)\n',
    '            .putBoolean(KEY_SPATIAL_AUDIO, true)\n'
    '            .putString(KEY_SPATIAL_AUDIO_MODE, SpatialAudioMode.AUTO.name)\n'
    '            .putBoolean(KEY_SPATIAL_AUDIO_ON_PHONE_SPEAKER, false)\n'
    '            .putBoolean(KEY_SPATIAL_AUDIO_LEARNING_ENABLED, true)\n',
)
replace_once(
    APP,
    "        spatialAudio.value = prefs.getBoolean(KEY_SPATIAL_AUDIO, false)\n"
    "        spatialAudioByTrack.value = readSpatialAudioByTrack()\n",
    "        spatialAudioMode.value = if (prefs.contains(KEY_SPATIAL_AUDIO_MODE)) {\n"
    "            runCatching {\n"
    "                SpatialAudioMode.valueOf(\n"
    "                    prefs.getString(KEY_SPATIAL_AUDIO_MODE, SpatialAudioMode.AUTO.name) ?: SpatialAudioMode.AUTO.name,\n"
    "                )\n"
    "            }.getOrDefault(SpatialAudioMode.AUTO)\n"
    "        } else if (prefs.getBoolean(KEY_SPATIAL_AUDIO, false)) {\n"
    "            SpatialAudioMode.AUTO\n"
    "        } else {\n"
    "            SpatialAudioMode.OFF\n"
    "        }\n"
        "        spatialAudio.value = spatialAudioMode.value != SpatialAudioMode.OFF\n"
    "        spatialAudioByTrack.value = readSpatialAudioByTrack()\n"
    "        spatialAudioRecords.value = readSpatialAudioRecords()\n"
    "        spatialAudioTrackPreferences.value = readSpatialAudioTrackPreferences()\n"
    "        val migratedSpatialRecords = LinkedHashMap(spatialAudioRecords.value)\n"
    "        spatialAudioByTrack.value.forEach { (id, enabled) ->\n"
    "            if (!migratedSpatialRecords.containsKey(id)) {\n"
    "                migratedSpatialRecords[id] = SpatialAudioTrackRecord(\n"
    "                    trackId = id, title = \"\", artist = \"\",\n"
    "                    preference = if (enabled) SpatialAudioPreference.FORCE_ON else SpatialAudioPreference.FORCE_OFF,\n"
    "                    feedback = if (enabled) SpatialAudioFeedback.ON else SpatialAudioFeedback.OFF,\n"
    "                    updatedAtMs = System.currentTimeMillis(),\n"
    "                )\n"
    "            }\n"
    "        }\n"
    "        if (migratedSpatialRecords.size != spatialAudioRecords.value.size) persistSpatialAudioRecords(migratedSpatialRecords)\n"
    "        spatialAudioTrackPreferences.value = readSpatialAudioTrackPreferences()\n"
    "        val initialSpatialRecords = spatialAudioRecords.value\n"
    "        spatialAudioIoExecutor.execute {\n"
    "            spatialAudioTrainingExamples.value = buildSpatialAudioExamples(initialSpatialRecords)\n"
    "        }\n"
    "        spatialAudioOnPhoneSpeaker.value = prefs.getBoolean(KEY_SPATIAL_AUDIO_ON_PHONE_SPEAKER, false)\n"
    "        spatialAudioLearningEnabled.value = prefs.getBoolean(KEY_SPATIAL_AUDIO_LEARNING_ENABLED, true)\n",
)
SPATIAL_METHODS = r'''
    /** Master switch: On selects the Auto policy; Off disables Spatial Audio. */
    fun setSpatialAudio(value: Boolean) {
        setSpatialAudioMode(if (value) SpatialAudioMode.AUTO else SpatialAudioMode.OFF)
    }

    fun setSpatialAudioMode(value: SpatialAudioMode) {
        spatialAudioMode.value = value
        spatialAudio.value = value != SpatialAudioMode.OFF
        prefs.edit()
            .putString(KEY_SPATIAL_AUDIO_MODE, value.name)
            .putBoolean(KEY_SPATIAL_AUDIO, spatialAudio.value)
            .apply()
    }

    fun setSpatialAudioOnPhoneSpeaker(value: Boolean) {
        spatialAudioOnPhoneSpeaker.value = value
        prefs.edit().putBoolean(KEY_SPATIAL_AUDIO_ON_PHONE_SPEAKER, value).apply()
    }

    /** Stops personal profiling/training but does not silently disable the Auto effect. */
    fun setSpatialAudioLearningEnabled(value: Boolean) {
        spatialAudioLearningEnabled.value = value
        prefs.edit().putBoolean(KEY_SPATIAL_AUDIO_LEARNING_ENABLED, value).apply()
    }

    fun spatialAudioPreference(trackId: String?): SpatialAudioPreference =
        trackId?.takeIf { it.isNotBlank() }?.let { spatialAudioTrackPreferences.value[it] }
            ?: SpatialAudioPreference.AUTO

    /** Compatibility view for existing Boolean callers. Auto starts On for eligible stereo. */
    fun spatialAudioFor(trackId: String?): Boolean {
        if (spatialAudioMode.value == SpatialAudioMode.OFF) return false
        return when (spatialAudioPreference(trackId)) {
            SpatialAudioPreference.FORCE_OFF -> false
            SpatialAudioPreference.FORCE_ON, SpatialAudioPreference.AUTO -> true
        }
    }

    fun setSpatialAudioForTrack(trackId: String, value: Boolean) {
        setSpatialAudioPreference(
            trackId = trackId,
            title = spatialAudioRecords.value[trackId]?.title.orEmpty(),
            artist = spatialAudioRecords.value[trackId]?.artist.orEmpty(),
            preference = if (value) SpatialAudioPreference.FORCE_ON else SpatialAudioPreference.FORCE_OFF,
        )
    }

    /** Only explicit per-track On/Off choices become labels. Auto clears an override, not feedback. */
    @Synchronized
    fun setSpatialAudioPreference(
        trackId: String,
        title: String,
        artist: String,
        preference: SpatialAudioPreference,
    ) {
        if (trackId.isBlank()) return
        val previous = spatialAudioRecords.value[trackId] ?: SpatialAudioTrackRecord(trackId, title, artist)
        val feedback = when (preference) {
            SpatialAudioPreference.FORCE_ON -> SpatialAudioFeedback.ON
            SpatialAudioPreference.FORCE_OFF -> SpatialAudioFeedback.OFF
            SpatialAudioPreference.AUTO -> previous.feedback
        }
        val records = LinkedHashMap(spatialAudioRecords.value)
        records[trackId] = previous.copy(
            title = title.ifBlank { previous.title },
            artist = artist.ifBlank { previous.artist },
            preference = preference,
            feedback = feedback,
            updatedAtMs = System.currentTimeMillis(),
        )
        val preferences = LinkedHashMap(spatialAudioTrackPreferences.value)
        if (preference == SpatialAudioPreference.AUTO) preferences.remove(trackId)
        else preferences[trackId] = preference
        spatialAudioTrackPreferences.value = preferences

        // Keep the old Boolean map readable by earlier app versions.
        val legacy = LinkedHashMap(spatialAudioByTrack.value)
        when (preference) {
            SpatialAudioPreference.AUTO -> legacy.remove(trackId)
            SpatialAudioPreference.FORCE_ON -> legacy[trackId] = true
            SpatialAudioPreference.FORCE_OFF -> legacy[trackId] = false
        }
        while (legacy.size > MAX_SPATIAL_TRACKS) legacy.remove(legacy.keys.first())
        spatialAudioByTrack.value = legacy
        persistSpatialAudioRecords(records)
        val legacySnapshot = legacy.toMap()
        spatialAudioIoExecutor.execute {
            val json = org.json.JSONObject()
            legacySnapshot.forEach { (id, enabled) -> json.put(id, enabled) }
            prefs.edit().putString(KEY_SPATIAL_AUDIO_BY_TRACK, json.toString()).apply()
        }
    }

    /** Stores scalar mix statistics only; decoded audio itself is never retained. */
    @Synchronized
    fun setSpatialAudioProfile(trackId: String, title: String, artist: String, profile: SpatialAudioProfile) {
        if (trackId.isBlank() || !profile.isUsable) return
        val previous = spatialAudioRecords.value[trackId] ?: SpatialAudioTrackRecord(trackId, title, artist)
        val next = LinkedHashMap(spatialAudioRecords.value)
        next[trackId] = previous.copy(
            title = title.ifBlank { previous.title },
            artist = artist.ifBlank { previous.artist },
            profile = profile,
            updatedAtMs = System.currentTimeMillis(),
        )
        persistSpatialAudioRecords(next)
    }

    fun spatialAudioExamples(): List<SpatialAudioExample> = spatialAudioTrainingExamples.value

    private fun buildSpatialAudioExamples(records: Map<String, SpatialAudioTrackRecord>): List<SpatialAudioExample> =
        records.values.mapNotNull { record ->
            val profile = record.profile?.takeIf { it.isUsable } ?: return@mapNotNull null
            if (record.feedback == SpatialAudioFeedback.NONE) return@mapNotNull null
            SpatialAudioExample(record.trackId, record.artist, record.feedback, profile)
        }

    private fun persistSpatialAudioRecords(records: Map<String, SpatialAudioTrackRecord>) {
        val bounded = LinkedHashMap<String, SpatialAudioTrackRecord>()
        records.values.sortedByDescending { it.updatedAtMs }.take(MAX_SPATIAL_AUDIO_RECORDS)
            .forEach { bounded[it.trackId] = it }
        spatialAudioRecords.value = bounded
        spatialAudioIoExecutor.execute {
            spatialAudioTrainingExamples.value = buildSpatialAudioExamples(bounded)
            val root = org.json.JSONObject()
            bounded.forEach { (id, record) ->
                val item = org.json.JSONObject()
                    .put("title", record.title)
                    .put("artist", record.artist)
                    .put("preference", record.preference.name)
                    .put("feedback", record.feedback.name)
                    .put("updatedAt", record.updatedAtMs)
                record.profile?.let { p ->
                    item.put("profile", org.json.JSONObject()
                        .put("sampleRateHz", p.sampleRateHz)
                        .put("frameCount", p.frameCount)
                        .put("stereoWidth", p.stereoWidth.toDouble())
                        .put("channelCorrelation", p.channelCorrelation.toDouble())
                        .put("lowFrequencySideRatio", p.lowFrequencySideRatio.toDouble())
                        .put("highFrequencyRatio", p.highFrequencyRatio.toDouble())
                        .put("crestFactor", p.crestFactor.toDouble())
                        .put("rms", p.rms.toDouble()))
                }
                root.put(id, item)
            }
            prefs.edit().putString(KEY_SPATIAL_AUDIO_RECORDS, root.toString()).apply()
        }
    }

    private fun readSpatialAudioRecords(): Map<String, SpatialAudioTrackRecord> {
        val raw = prefs.getString(KEY_SPATIAL_AUDIO_RECORDS, null) ?: return emptyMap()
        return runCatching {
            val root = org.json.JSONObject(raw)
            val records = LinkedHashMap<String, SpatialAudioTrackRecord>()
            val keys = root.keys()
            while (keys.hasNext()) {
                val id = keys.next()
                val item = root.optJSONObject(id) ?: continue
                val pref = runCatching {
                    SpatialAudioPreference.valueOf(item.optString("preference", "AUTO"))
                }.getOrDefault(SpatialAudioPreference.AUTO)
                val feedback = runCatching {
                    SpatialAudioFeedback.valueOf(item.optString("feedback", "NONE"))
                }.getOrDefault(SpatialAudioFeedback.NONE)
                val profileJson = item.optJSONObject("profile")
                val profile = profileJson?.let { p ->
                    SpatialAudioProfile(
                        sampleRateHz = p.optInt("sampleRateHz", 0),
                        frameCount = p.optLong("frameCount", 0L),
                        stereoWidth = p.optDouble("stereoWidth", Double.NaN).toFloat(),
                        channelCorrelation = p.optDouble("channelCorrelation", Double.NaN).toFloat(),
                        lowFrequencySideRatio = p.optDouble("lowFrequencySideRatio", Double.NaN).toFloat(),
                        highFrequencyRatio = p.optDouble("highFrequencyRatio", Double.NaN).toFloat(),
                        crestFactor = p.optDouble("crestFactor", Double.NaN).toFloat(),
                        rms = p.optDouble("rms", Double.NaN).toFloat(),
                    ).takeIf { it.isUsable }
                }
                records[id] = SpatialAudioTrackRecord(
                    trackId = id,
                    title = item.optString("title", ""),
                    artist = item.optString("artist", ""),
                    preference = pref,
                    feedback = feedback,
                    profile = profile,
                    updatedAtMs = item.optLong("updatedAt", 0L),
                )
            }
            records
        }.getOrDefault(emptyMap())
    }

    private fun readSpatialAudioTrackPreferences(): Map<String, SpatialAudioPreference> {
        val result = LinkedHashMap<String, SpatialAudioPreference>()
        spatialAudioRecords.value.forEach { (id, record) ->
            if (record.preference != SpatialAudioPreference.AUTO) result[id] = record.preference
        }
        spatialAudioByTrack.value.forEach { (id, enabled) ->
            if (!result.containsKey(id)) {
                result[id] = if (enabled) SpatialAudioPreference.FORCE_ON else SpatialAudioPreference.FORCE_OFF
            }
        }
        return result
    }

    private fun readSpatialAudioByTrack(): Map<String, Boolean> {
        val raw = prefs.getString(KEY_SPATIAL_AUDIO_BY_TRACK, null) ?: return emptyMap()
        return runCatching {
            val json = org.json.JSONObject(raw)
            val result = LinkedHashMap<String, Boolean>()
            val keys = json.keys()
            while (keys.hasNext()) {
                val id = keys.next()
                result[id] = json.optBoolean(id, false)
            }
            result
        }.getOrDefault(emptyMap())
    }

'''
# Preserve upstream mix-transition methods interleaved with the legacy spatial methods.
replace_between(APP, "    fun setSpatialAudio(value: Boolean) {\n", "    /** Menyimpan titik mix keluar", "")
replace_between(APP, "    /** Spatial audio for [trackId]: its own saved choice, else the global switch. */\n", "    fun setEqualizerEnabled(value: Boolean) {\n", SPATIAL_METHODS)
insert_after(
    APP,
    '    private const val KEY_SPATIAL_AUDIO_BY_TRACK = "spatial_audio_by_track"\n',
    '    private const val KEY_SPATIAL_AUDIO_MODE = "spatial_audio_mode"\n'
    '    private const val KEY_SPATIAL_AUDIO_ON_PHONE_SPEAKER = "spatial_audio_on_phone_speaker"\n'
    '    private const val KEY_SPATIAL_AUDIO_LEARNING_ENABLED = "spatial_audio_learning_enabled"\n'
    '    private const val KEY_SPATIAL_AUDIO_RECORDS = "spatial_audio_records_v2"\n'
    '    private const val MAX_SPATIAL_AUDIO_RECORDS = 400\n',
)
replace_once(
    APP,
    '        KEY_ONBOARDING_COMPLETE,\n    )',
    '        KEY_ONBOARDING_COMPLETE,\n'
    '        KEY_SPATIAL_AUDIO_RECORDS,\n'
    '    )',
)

PLAYBACK = "app/src/main/java/com/music/zenith/playback/PlaybackService.kt"
old_builder = (
    "    ): ExoPlayer = ExoPlayer.Builder(this)\n"
    "        .setRenderersFactory(silenceSkippingRenderers(spatial, equalizer, filter, loudness))\n"
    "        .setMediaSourceFactory(requireNotNull(mediaSourceFactory))\n"
    "        .setLoadControl(farBufferingLoadControl())\n"
    "        .setAudioAttributes(AUDIO_ATTRIBUTES, /* handleAudioFocus = */ ownsSession)\n"
    "        .setHandleAudioBecomingNoisy(ownsSession)\n"
    "        // Back restarts the track once you're this far into it; only a\n"
    "        // press before that steps to the previous one.\n"
    "        .setMaxSeekToPreviousPositionMs(BACK_RESTARTS_AFTER_MS)\n"
    "        .build()\n"
)
new_builder = (
    "    ): ExoPlayer {\n"
    "        spatial.onProfileReady = { trackId, title, artist, profile ->\n"
    "            scope.launch(Dispatchers.IO) {\n"
    "                AppSettings.setSpatialAudioProfile(trackId, title, artist, profile)\n"
    "            }\n"
    "        }\n"
    "        val built = ExoPlayer.Builder(this)\n"
    "            .setRenderersFactory(silenceSkippingRenderers(spatial, equalizer, filter, loudness))\n"
    "            .setMediaSourceFactory(requireNotNull(mediaSourceFactory))\n"
    "            .setLoadControl(farBufferingLoadControl())\n"
    "            .setAudioAttributes(AUDIO_ATTRIBUTES, /* handleAudioFocus = */ ownsSession)\n"
    "            .setHandleAudioBecomingNoisy(ownsSession)\n"
    "            .setMaxSeekToPreviousPositionMs(BACK_RESTARTS_AFTER_MS)\n"
    "            .build()\n"
    "        built.addListener(object : Player.Listener {\n"
    "            override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {\n"
    "                val song = mediaItem?.toSong()\n"
    "                val trackId = mediaItem?.mediaId?.takeIf { it.isNotBlank() }\n"
    "                    ?: song?.videoId?.takeIf { it.isNotBlank() }\n"
    "                val atmos = trackId?.let { NerdStats.declaredFormat(it)?.isDolbyAtmos == true } == true\n"
    "                val profiled = trackId?.let { AppSettings.spatialAudioRecords.value[it]?.profile?.isUsable == true } == true\n"
    "                spatial.setTrackContext(trackId, song?.title, song?.artist, allowProfile = !atmos && !profiled)\n"
    "                applySpatialAudioEnabled(trackId)\n"
    "            }\n"
    "        })\n"
    "        return built\n"
    "    }\n"
)
replace_once(PLAYBACK, old_builder, new_builder)
replace_once(
    PLAYBACK,
    "        scope.launch {\n"
    "            combine(\n"
    "                AppSettings.spatialAudio,\n"
    "                AppSettings.spatialAudioByTrack,\n"
    "            ) { global, perTrack -> global to perTrack }\n"
    "                .collect { applySpatialAudioEnabled() }\n"
    "        }\n",
    "        scope.launch {\n"
    "            combine(\n"
    "                AppSettings.spatialAudioMode,\n"
    "                AppSettings.spatialAudioTrackPreferences,\n"
    "                AppSettings.spatialAudioRecords,\n"
    "                AppSettings.spatialAudioTrainingExamples,\n"
    "            ) { _, _, _, _ -> Unit }\n"
    "                .combine(AppSettings.spatialAudioOnPhoneSpeaker) { _, _ -> Unit }\n"
    "                .combine(AppSettings.spatialAudioLearningEnabled) { _, _ -> Unit }\n"
    "                .combine(AudioOutputStatus.current.map { it.routeKind to it.dspAvailable }.distinctUntilChanged()) { _, _ -> Unit }\n"
    "                .collect { applySpatialAudioEnabled() }\n"
    "        }\n",
)
old_apply = (
    "    /**\n"
    "     * The effective spatial-audio state: the user's toggle, unless the\n"
    "     * active player's decoder is currently on a Dolby Atmos (E-AC-3 JOC)\n"
    "     * stream, in which case it's forced off. [activeTrackIsDolbyAtmos] only\n"
    "     * ever describes the active player — see [formatListener] — so both\n"
    "     * processors are kept in lockstep rather than tracking a role swap.\n"
    "     */\n"
    "    private fun applySpatialAudioEnabled(\n"
    "        mediaId: String? = player?.currentMediaItem?.mediaId,\n"
    "    ) {\n"
    "        val enabled = AppSettings.spatialAudioFor(mediaId) && !activeTrackIsDolbyAtmos\n"
    "        spatialAudioProcessorA.enabled = enabled\n"
    "        spatialAudioProcessorB.enabled = enabled\n"
    "    }\n"
)
new_apply = (
    "    /** Resolve each player's track, listener feedback, local mix similarity and output safety gates. */\n"
    "    private fun applySpatialAudioEnabled(mediaId: String? = player?.currentMediaItem?.mediaId) {\n"
    "        val output = AudioOutputStatus.current.value\n"
    "        val mode = AppSettings.spatialAudioMode.value\n"
    "        val examples = AppSettings.spatialAudioExamples()\n"
    "        val allowPhoneSpeaker = AppSettings.spatialAudioOnPhoneSpeaker.value\n"
    "        val learningEnabled = AppSettings.spatialAudioLearningEnabled.value\n"
    "        fun resolve(processor: SpatialAudioProcessor): SpatialAudioDecision? {\n"
    "            if (processor.learningEnabled != learningEnabled) processor.learningEnabled = learningEnabled\n"
    "            val trackId = processor.currentTrackId ?: return null\n"
    "            val preference = AppSettings.spatialAudioTrackPreferences.value[trackId] ?: SpatialAudioPreference.AUTO\n"
    "            val profile = AppSettings.spatialAudioRecords.value[trackId]?.profile\n"
    "            val atmos = NerdStats.declaredFormat(trackId)?.isDolbyAtmos == true ||\n"
    "                (trackId == player?.currentMediaItem?.mediaId && activeTrackIsDolbyAtmos)\n"
    "            if (atmos) processor.setTrackContext(trackId, processor.currentTitle, processor.currentArtist, allowProfile = false)\n"
    "            return SpatialAudioLearner.decide(\n"
    "                mode = mode, preference = preference, profile = profile, artist = processor.currentArtist,\n"
    "                examples = examples, learningEnabled = learningEnabled,\n"
    "                isPhoneSpeaker = output.routeKind == AudioRouting.Kind.PHONE,\n"
    "                allowOnPhoneSpeaker = allowPhoneSpeaker, isDolbyAtmos = atmos, dspAvailable = output.dspAvailable,\n"
    "            )\n"
    "        }\n"
    "        val decisionA = resolve(spatialAudioProcessorA)\n"
    "        val decisionB = resolve(spatialAudioProcessorB)\n"
    "        spatialAudioProcessorA.enabled = decisionA?.enabled == true\n"
    "        spatialAudioProcessorB.enabled = decisionB?.enabled == true\n"
    "        val activeId = player?.currentMediaItem?.mediaId ?: mediaId\n"
    "        val activeProcessor = when (activeId) {\n"
    "            spatialAudioProcessorA.currentTrackId -> spatialAudioProcessorA\n"
    "            spatialAudioProcessorB.currentTrackId -> spatialAudioProcessorB\n"
    "            else -> null\n"
    "        }\n"
    "        AppSettings.spatialAudioCurrentTrackId.value = activeProcessor?.currentTrackId.orEmpty()\n"
    "        AppSettings.spatialAudioCurrentTrackTitle.value = activeProcessor?.currentTitle.orEmpty()\n"
    "        AppSettings.spatialAudioCurrentTrackArtist.value = activeProcessor?.currentArtist.orEmpty()\n"
    "        AppSettings.spatialAudioCurrentDecision.value = when (activeProcessor) {\n"
    "            spatialAudioProcessorA -> decisionA\n"
    "            spatialAudioProcessorB -> decisionB\n"
    "            else -> null\n"
    "        }\n"
    "    }\n"
)
replace_once(PLAYBACK, old_apply, new_apply)

MENU = "app/src/main/java/com/music/zenith/ui/components/SongActionsMenu.kt"
insert_after(MENU, "import com.music.zenith.playback.SleepTimer\n",
    "import com.music.zenith.playback.SpatialAudioDecision\n"
    "import com.music.zenith.playback.SpatialAudioDecisionReason\n"
    "import com.music.zenith.playback.SpatialAudioPreference\n")
replace_once(MENU,
    "    onToggleSpatialAudio: (() -> Unit)? = null,\n"
    "    /** The track's effective spatial-audio state, so the row offers the opposite. */\n"
    "    spatialAudioOn: Boolean = false,",
    "    onSetSpatialAudioPreference: ((SpatialAudioPreference) -> Unit)? = null,\n"
    "    spatialAudioPreference: SpatialAudioPreference = SpatialAudioPreference.AUTO,\n"
    "    spatialAudioDecision: SpatialAudioDecision? = null,")
insert_after(MENU, "    val isOffline = song.localUri != null\n",
    "\n    var spatialPreference by remember(song.videoId) { mutableStateOf(spatialAudioPreference) }\n")
menu_row_old = (
    "            // Stays open after a tap: the label flips in place and the change\n"
    "            // is audible at once, so the two settings can be compared by ear.\n"
    "            onToggleSpatialAudio?.let {\n"
    "                ActionRow(\n"
    "                    icon = SfIcons.SurroundSound,\n"
    "                    label = stringResource(\n"
    "                        if (spatialAudioOn) R.string.spatial_audio_prefer_off else R.string.spatial_audio_prefer_on,\n"
    "                    ),\n"
    "                    accent = palette.accent,\n"
    "                    onClick = it,\n"
    "                )\n"
    "            }\n"
)
menu_row_current = (
    "            // Stays open after a tap: the label flips in place and the change\n"
    "            // is audible at once, so the two settings can be compared by ear.\n"
    "            onToggleSpatialAudio?.let {\n"
    "                ActionRow(\n"
    "                    icon = SfIcons.SurroundSound,\n"
    "                    label = stringResource(R.string.spatial_audio),\n"
    "                    value = stringResource(\n"
    "                        if (spatialAudioOn) R.string.spatial_audio_state_on else R.string.spatial_audio_state_off,\n"
    "                    ),\n"
    "                    tint = if (spatialAudioOn) palette.accent else null,\n"
    "                    description = stringResource(R.string.spatial_audio_this_song_only),\n"
    "                    accent = if (spatialAudioOn) palette.accent else palette.onBackgroundVariant,\n"
    "                    onClick = it,\n"
    "                )\n"
    "            }\n"
)
# Upstream 2026-11-26 uses a status and per-song explanation.
menu_source = read(MENU)
menu_matches = [row for row in (menu_row_old, menu_row_current) if menu_source.count(row) == 1]
if len(menu_matches) != 1:
    raise SystemExit("Spatial Audio menu row changed beyond reviewed variants")
replace_once(MENU, menu_matches[0],
    "            // One binary per-track control. Auto is internal policy, never a third toggle.\n"
    "            onSetSpatialAudioPreference?.let { setPreference ->\n"
    "                val isAutomatic = spatialPreference == SpatialAudioPreference.AUTO &&\n"
    "                    (spatialAudioDecision == null || spatialAudioDecision.reason in setOf(\n"
    "                        SpatialAudioDecisionReason.AUTO_DEFAULT_ON,\n"
    "                        SpatialAudioDecisionReason.AUTO_NO_PROFILE,\n"
    "                        SpatialAudioDecisionReason.AUTO_INSUFFICIENT_EVIDENCE,\n"
    "                        SpatialAudioDecisionReason.AUTO_LOW_INDEPENDENT_EVIDENCE,\n"
    "                        SpatialAudioDecisionReason.AUTO_UNCERTAIN,\n"
    "                        SpatialAudioDecisionReason.AUTO_LEARNED_ON,\n"
    "                        SpatialAudioDecisionReason.AUTO_LEARNED_OFF,\n"
    "                    ))\n"
    "                val effectiveOn = when {\n"
    "                    spatialPreference == SpatialAudioPreference.FORCE_OFF -> false\n"
    "                    spatialAudioDecision != null -> spatialAudioDecision.enabled\n"
    "                    else -> true\n"
    "                }\n"
    "                val greenAutoOn = isAutomatic && effectiveOn\n"
    "                val status = when {\n"
    "                    isAutomatic && effectiveOn -> R.string.spatial_audio_auto_on\n"
    "                    isAutomatic -> R.string.spatial_audio_auto_off\n"
    "                    effectiveOn -> R.string.spatial_audio_mode_on\n"
    "                    else -> R.string.spatial_audio_mode_off\n"
    "                }\n"
    "                ActionRow(\n"
    "                    icon = SfIcons.SurroundSound,\n"
    "                    label = stringResource(R.string.spatial_audio),\n"
    "                    value = stringResource(status),\n"
    "                    tint = if (greenAutoOn) Color(0xFF34C759) else null,\n"
    "                    description = stringResource(R.string.spatial_audio_this_song_only),\n"
    "                    accent = if (greenAutoOn) Color(0xFF34C759) else palette.accent,\n"
    "                    onClick = {\n"
    "                        val nextPreference = if (effectiveOn) SpatialAudioPreference.FORCE_OFF else SpatialAudioPreference.FORCE_ON\n"
    "                        setPreference(nextPreference)\n"
    "                        spatialPreference = nextPreference\n"
    "                    },\n"
    "                )\n"
    "            }\n",
)
# The callback is renamed in visibility guards independently of surrounding
# actions. Upstream may add or reorder actions (e.g. Edit transition).
# Only a standalone null-check is eligible; any other legacy usage fails closed.
import re
menu_source = read(MENU)
legacy_predicate = re.compile(r"\bonToggleSpatialAudio\s*!=\s*null\b")
matches = list(legacy_predicate.finditer(menu_source))
if not matches:
    raise SystemExit("Spatial Audio menu visibility predicate missing")
if len(matches) != len(re.findall(r"\bonToggleSpatialAudio\b", menu_source)):
    raise SystemExit("Spatial Audio menu contains an unreviewed callback use")
write(MENU, legacy_predicate.sub("onSetSpatialAudioPreference != null", menu_source))
if "onToggleSpatialAudio" in read(MENU):
    raise SystemExit("Spatial Audio menu still references the retired callback")
MAIN = "app/src/main/java/com/music/zenith/MainActivity.kt"
insert_after(MAIN, "import com.music.zenith.data.settings.AppSettings\n", "import com.music.zenith.playback.SpatialAudioPreference\n")
replace_once(MAIN,
    "            val trackSpatialOverrides by AppSettings.spatialAudioByTrack.collectAsStateWithLifecycle()\n"
    "            val spatialAudioGlobal by AppSettings.spatialAudio.collectAsStateWithLifecycle()\n"
    "            val spatialAudioOn = trackSpatialOverrides[song.videoId] ?: spatialAudioGlobal\n",
    "            val trackSpatialPreferences by AppSettings.spatialAudioTrackPreferences.collectAsStateWithLifecycle()\n"
    "            val spatialAudioPreference = trackSpatialPreferences[song.videoId] ?: SpatialAudioPreference.AUTO\n"
    "            val currentSpatialAudioTrackId by AppSettings.spatialAudioCurrentTrackId.collectAsStateWithLifecycle()\n"
    "            val currentSpatialAudioDecision by AppSettings.spatialAudioCurrentDecision.collectAsStateWithLifecycle()\n"
    "            val spatialAudioDecision = if (fromPlayer && currentSpatialAudioTrackId == song.videoId) currentSpatialAudioDecision else null\n")
replace_once(MAIN,
    "                onToggleSpatialAudio = if (fromPlayer && song.videoId.isNotBlank()) {\n"
    "                    { AppSettings.setSpatialAudioForTrack(song.videoId, !spatialAudioOn) }\n"
    "                } else {\n"
    "                    null\n"
    "                },\n"
    "                spatialAudioOn = spatialAudioOn,\n",
    "                onSetSpatialAudioPreference = if (fromPlayer && song.videoId.isNotBlank()) {\n"
    "                    { preference -> AppSettings.setSpatialAudioPreference(song.videoId, song.title, song.artist, preference) }\n"
    "                } else {\n"
    "                    null\n"
    "                },\n"
    "                spatialAudioPreference = spatialAudioPreference,\n"
    "                spatialAudioDecision = spatialAudioDecision,\n")

UI = "app/src/main/java/com/music/zenith/ui/screens/SettingsSheet.kt"

insert_after(UI, "    val spatialAudio by AppSettings.spatialAudio.collectAsStateWithLifecycle()\n",

    "    val spatialAudioOnPhoneSpeaker by AppSettings.spatialAudioOnPhoneSpeaker.collectAsStateWithLifecycle()\n"
    "    val spatialAudioLearningEnabled by AppSettings.spatialAudioLearningEnabled.collectAsStateWithLifecycle()\n")
# Keep the upstream two-state IosSwitch; true maps to Auto and false to Off.
insert_after(UI,
    "            }\n            // The system panel is not listed here as well. A device with a\n",
    "\n"
    "            val spatialSpeakerTitle = stringResource(R.string.spatial_audio_phone_speaker)\n"
    "            row(spatialSpeakerTitle, \"spatial audio\", \"speaker\", \"output\") {\n"
    "                SettingsRow(\n"
    "                    title = spatialSpeakerTitle,\n"
    "                    subtitle = stringResource(R.string.spatial_audio_phone_speaker_subtitle),\n"
    "                    trailing = { IosSwitch(checked = spatialAudioOnPhoneSpeaker, onCheckedChange = AppSettings::setSpatialAudioOnPhoneSpeaker) },\n"
    "                    onClick = { AppSettings.setSpatialAudioOnPhoneSpeaker(!spatialAudioOnPhoneSpeaker) },\n"
    "                )\n"
    "            }\n"
    "            val spatialLearningTitle = stringResource(R.string.spatial_audio_learning_enabled)\n"
    "            row(spatialLearningTitle, \"spatial audio\", \"learning\", \"automatic\") {\n"
    "                SettingsRow(\n"
    "                    title = spatialLearningTitle,\n"
    "                    subtitle = stringResource(R.string.spatial_audio_learning_enabled_subtitle),\n"
    "                    trailing = { IosSwitch(checked = spatialAudioLearningEnabled, onCheckedChange = AppSettings::setSpatialAudioLearningEnabled) },\n"
    "                    onClick = { AppSettings.setSpatialAudioLearningEnabled(!spatialAudioLearningEnabled) },\n"
    "                )\n"
    "            }\n")
STRINGS = "app/src/main/res/values/strings.xml"
insert_after(STRINGS,
    '    <string name="spatial_audio_subtitle">Widens stereo tracks for a more immersive feel</string>\n',
    '    <string name="spatial_audio_mode_auto">Auto</string>\n'
    '    <string name="spatial_audio_auto_on">Auto · On</string>\n'
    '    <string name="spatial_audio_auto_off">Auto · Off</string>\n'
    '    <string name="spatial_audio_mode_on">On</string>\n'
    '    <string name="spatial_audio_mode_off">Off</string>\n'
    '    <string name="spatial_audio_phone_speaker">Allow on phone speaker</string>\n'
    '    <string name="spatial_audio_phone_speaker_subtitle">Off by default. Headphones and external audio outputs remain eligible.</string>\n'
    '    <string name="spatial_audio_learning_enabled">Personal learning</string>\n'
    '    <string name="spatial_audio_learning_enabled_subtitle">Learn from explicit per-track On or Off choices. Audio is never stored.</string>\n',
)


# Restore only missing translated resources. Keep upstream translations intact,
# and run after storage and spatial resources have been added to the base file.
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

LOCALE_TRANSLATIONS = {
    "in": {
        "glass_section_bar_tabs": "Tab navigasi",
        "glass_section_bar_player": "Bilah navigasi - Pemutar",
        "glass_section_bar_spacing": "Bilah navigasi - Jarak dan posisi",
        "glass_section_bar_collapsed": "Bilah navigasi - Ringkas (saat menggulir)",
        "glass_footer_bar_size": "Ukuran manual bilah navigasi mengambang. Tinggi mengikuti ukuran ikon, padding, dan inset. Satuan dp.",
        "glass_footer_bar_collapsed": "Baris ringkas yang ditampilkan saat menggulir ke bawah.",
        "glass_bar_edge_depth": "Kedalaman tepi bilah",
        "glass_bar_tab_icon": "Ukuran ikon",
        "glass_bar_tab_padding": "Padding vertikal tab",
        "glass_bar_label_gap": "Jarak ikon ke label",
        "glass_bar_pill_inset": "Inset pilihan",
        "glass_bar_player_height": "Tinggi pemutar",
        "glass_bar_player_art": "Ukuran sampul",
        "glass_bar_player_title": "Ukuran teks judul",
        "glass_bar_player_artist": "Ukuran teks artis",
        "glass_bar_gap": "Jarak pemutar dan tab",
        "glass_bar_side": "Margin samping",
        "glass_bar_lift": "Jarak dari bawah",
        "glass_bar_inline_side": "Margin samping",
        "glass_bar_inline_gap": "Jarak antar item",
        "glass_bar_inline_lift": "Offset vertikal",
        "glass_bar_reset": "Atur ulang ukuran bilah navigasi",
        "sort_date_added_oldest": "Tanggal ditambahkan (terlama dahulu)",
        "choose_profile": "Pilih profil",
        "shelf_similar_to": "Mirip dengan %1$s",
        "shelf_for_you": "Untuk Anda",
        "shelf_shorts": "Video pendek",
        "shelf_charts": "Tangga lagu",
        "spatial_audio_mode_auto": "Otomatis",
        "spatial_audio_auto_on": "Otomatis · Nyala",
        "spatial_audio_auto_off": "Otomatis · Mati",
        "spatial_audio_mode_on": "Nyala",
        "spatial_audio_mode_off": "Mati",
        "spatial_audio_phone_speaker": "Izinkan di speaker ponsel",
        "spatial_audio_phone_speaker_subtitle": "Nonaktif secara bawaan. Headphone dan keluaran audio eksternal tetap dapat digunakan.",
        "spatial_audio_learning_enabled": "Pembelajaran pribadi",
        "spatial_audio_learning_enabled_subtitle": "Belajar dari pilihan Nyala atau Mati yang Anda buat untuk setiap lagu. Audio tidak pernah disimpan.",
        "music_download_saved": "Unduhan disimpan",
        "music_download_folder": "Folder unduhan",
        "music_folder_ready": "Folder brrMusic terhubung",
        "music_folder_required": "Pilih folder untuk brrMusic",
        "music_folder_choose": "Pilih folder unduhan",
        "music_folder_change": "Ubah folder unduhan",
        "music_folder_access_note": "Pilih brrMusic atau folder induknya untuk memberi akses. Izin audio seluruh perangkat tidak diperlukan.",
        "music_folder_change_note": "Mengubah folder tidak memindahkan file yang ada. Pilih kembali folder asal untuk memulihkan akses.",
        "music_folder_wait_for_downloads": "Tunggu unduhan selesai atau batalkan sebelum mengubah folder.",
        "music_folder_access_failed": "Tidak dapat mengakses folder brrMusic. Pilih folder yang dapat ditulisi.",
        "music_folder_download_cancelled": "Unduhan tidak dimulai. Akses folder diperlukan.",
        "music_folder_managed_in_downloads": "Dikelola di pengaturan Unduhan"
    },
    "ko": {
        "glass_section_bar_tabs": "탐색 모음 - 탭",
        "glass_section_bar_player": "탐색 모음 - 플레이어",
        "glass_section_bar_spacing": "탐색 모음 - 간격 및 위치",
        "glass_section_bar_collapsed": "탐색 모음 - 접힘 (스크롤 중)",
        "glass_footer_bar_size": "떠 있는 탐색 모음의 크기를 수동으로 설정합니다. 높이는 아이콘 크기, 패딩 및 안쪽 여백에 따라 달라집니다. 단위는 dp입니다.",
        "glass_footer_bar_collapsed": "아래로 스크롤할 때 표시되는 작은 행입니다.",
        "glass_bar_edge_depth": "모음 가장자리 깊이",
        "glass_bar_tab_icon": "아이콘 크기",
        "glass_bar_tab_padding": "탭 세로 여백",
        "glass_bar_label_gap": "아이콘과 라벨 간격",
        "glass_bar_pill_inset": "선택 영역 안쪽 여백",
        "glass_bar_player_height": "플레이어 높이",
        "glass_bar_player_art": "앨범 아트 크기",
        "glass_bar_player_title": "제목 글자 크기",
        "glass_bar_player_artist": "아티스트 글자 크기",
        "glass_bar_gap": "플레이어와 탭 간격",
        "glass_bar_side": "측면 여백",
        "glass_bar_lift": "하단으로부터 거리",
        "glass_bar_inline_side": "측면 여백",
        "glass_bar_inline_gap": "항목 간격",
        "glass_bar_inline_lift": "세로 위치 조정",
        "glass_bar_reset": "탐색 모음 크기 초기화",
        "sort_date_added_oldest": "추가 날짜 (오래된 순)",
        "choose_profile": "프로필 선택",
        "shelf_similar_to": "%1$s와 비슷한 음악",
        "shelf_for_you": "추천 음악",
        "shelf_shorts": "쇼츠",
        "shelf_charts": "차트",
        "spatial_audio_mode_auto": "자동",
        "spatial_audio_auto_on": "자동 · 켜짐",
        "spatial_audio_auto_off": "자동 · 꺼짐",
        "spatial_audio_mode_on": "켜짐",
        "spatial_audio_mode_off": "꺼짐",
        "spatial_audio_phone_speaker": "휴대전화 스피커에서 허용",
        "spatial_audio_phone_speaker_subtitle": "기본값은 꺼짐입니다. 헤드폰과 외부 오디오 출력은 계속 사용할 수 있습니다.",
        "spatial_audio_learning_enabled": "개인화 학습",
        "spatial_audio_learning_enabled_subtitle": "곡별로 직접 선택한 켜짐 또는 꺼짐을 학습합니다. 오디오는 저장하지 않습니다.",
        "music_download_saved": "다운로드 저장됨",
        "music_download_folder": "다운로드 폴더",
        "music_folder_ready": "brrMusic 폴더 연결됨",
        "music_folder_required": "brrMusic용 폴더 선택",
        "music_folder_choose": "다운로드 폴더 선택",
        "music_folder_change": "다운로드 폴더 변경",
        "music_folder_access_note": "brrMusic 또는 상위 폴더를 선택해 접근 권한을 부여하세요. 기기 전체 오디오 접근 권한은 필요하지 않습니다.",
        "music_folder_change_note": "폴더를 변경해도 기존 파일은 이동하지 않습니다. 접근 권한을 복원하려면 원래 폴더를 다시 선택하세요.",
        "music_folder_wait_for_downloads": "폴더를 변경하기 전에 다운로드가 끝날 때까지 기다리거나 취소하세요.",
        "music_folder_access_failed": "brrMusic 폴더에 접근할 수 없습니다. 쓰기 가능한 폴더를 선택하세요.",
        "music_folder_download_cancelled": "다운로드를 시작하지 않았습니다. 폴더 접근 권한이 필요합니다.",
        "music_folder_managed_in_downloads": "다운로드 설정에서 관리",
        "app_name": "Zenith",
        "spotify": "Spotify",
        "dolby_atmos": "Dolby Atmos",
        "spatial_audio_state_on": "켜짐",
        "spatial_audio_state_off": "꺼짐",
        "automix": "Automix [베타]",
        "bar_title_automix": "Automix",
        "equalizer_balance_left": "L",
        "equalizer_balance_right": "R",
        "cover_section_spotify": "Spotify Canvas",
        "glass_outside_nav_bar": "탐색 모음 외부 유리 효과",
        "glass_outside_nav_bar_subtitle": "탐색 모음과 미니 플레이어를 제외한 모든 화면에 유리 효과를 유지합니다. Android 12 이상에서만 지원됩니다.",
        "canvas_live_blur_panels": "가사 및 대기열에서 실시간 흐림 효과",
        "canvas_live_blur_panels_subtitle": "뒤에서 애니메이션 커버를 계속 재생합니다. 배터리 소모가 증가합니다.",
        "canvas_panel_default_backdrop": "가사 및 대기열 기본 배경",
        "canvas_panel_default_backdrop_subtitle": "Canvas의 마지막 프레임 대신 기존 메시 또는 흐린 커버를 사용합니다.",
        "artist_signatures_url_hint": "https://signatures.example.com",
        "ai_translate_use": "AI 번역 사용",
        "ai_translate_use_subtitle": "AI 모델로 가사를 번역합니다. 모든 제공자가 실패하면 내장 번역을 사용합니다.",
        "ai_translate_need_key": "아래에 API 키를 하나 이상 추가하세요. 그렇지 않으면 내장 번역을 사용합니다.",
        "ai_translate_order": "제공자 순서",
        "ai_translate_order_message": "첫 번째 제공자를 먼저 시도합니다. 제공자 또는 모든 키가 실패하면 다음 제공자를 사용합니다.",
        "ai_translate_builtin": "내장 번역",
        "ai_translate_flow_footer": "순서: 제공자 1 (첫 번째 키, 예비 키 순서) → 제공자 2 → 제공자 3 → 내장 번역. 사용량 제한 또는 거부된 키는 잠시 건너뜁니다.",
        "ai_translate_test": "연결 테스트",
        "ai_translate_test_subtitle": "활성화된 모든 제공자에게 짧은 문장 하나를 보냅니다.",
        "ai_translate_testing": "테스트 중…",
        "ai_translate_test_none": "활성화된 제공자에 API 키가 없습니다.",
        "ai_translate_last_used": "마지막 사용",
        "ai_translate_last_used_none": "아직 없음",
        "ai_provider_keys": "API 키",
        "ai_provider_keys_title": "%1$s API 키",
        "ai_provider_keys_none": "설정되지 않음",
        "ai_provider_keys_count": "%1$d개 설정됨, 순서대로 시도",
        "ai_provider_keys_message": "여러 키를 쉼표로 구분하세요. 첫 번째 키를 먼저 사용하고 한도에 도달하면 나머지 키를 사용합니다.",
        "ai_provider_model": "모델",
        "ai_provider_model_title": "%1$s 모델",
        "ai_provider_model_message": "API 키에서 직접 가져온 목록입니다.",
        "ai_provider_model_auto": "자동",
        "ai_provider_model_auto_detail": "API 키로 사용할 수 있는 최적의 모델",
        "ai_provider_test": "API 키 테스트",
        "ai_provider_test_subtitle": "모든 키와 모델의 응답 여부를 확인합니다.",
        "ai_model_search": "모델 검색",
        "ai_model_loading": "모델 불러오는 중…",
        "ai_model_retry": "다시 시도",
        "ai_model_none": "일치하는 모델 없음",
        "ai_provider_get_key": "%1$s에서 키 받기",
        "translation_target": "번역 대상 언어",
        "ai_translate_providers": "제공자",
        "ai_translate_providers_subtitle": "제공자별 활성화, API 키 및 모델",
        "ai_provider_pick": "제공자",
        "discord_login_rejected": "Discord에서 로그인을 거부했습니다. 연결을 해제하고 다시 로그인하세요.",
        "discord": "Discord",
        "pipeline_dsp": "DSP",
        "wifi": "Wi-Fi",
        "quality_hourly": "%1$s · %2$s",
        "replay_brand": "Zenith Replay",
        "replay_story_intro_a": "당신의 한 해\\n",
        "replay_story_intro_b": "음악과 함께.",
        "replay_story_intro_sub": "좋아하는 음악으로 가득한 한 해.",
        "replay_cta_relive": "한 해 다시 보기",
        "replay_cta_again": "다시 재생",
        "replay_story_minutes_a": "음악은 언제나 ",
        "replay_story_minutes_b": "함께했어요.",
        "replay_story_artist_a": "올해 가장 좋아한 ",
        "replay_story_artist_b": "목소리.",
        "replay_story_songs_a": "이 노래들은 ",
        "replay_story_songs_b": "당신 곁에 있었어요.",
        "replay_story_albums_a": "당신의 이야기가 된 ",
        "replay_story_albums_b": "앨범들.",
        "replay_story_personality_a": "당신의 음악 ",
        "replay_story_personality_b": "취향.",
        "replay_story_final_a": "모든 노래에는 ",
        "replay_story_final_b": "이야기가 있어요.",
        "replay_story_final_sub": "이것은 당신의 이야기였어요.",
        "replay_story_discovery_a": "당신이 발견한 ",
        "replay_story_discovery_b": "새로운 최애 음악.",
        "replay_story_journey_a": "당신의 한 해, ",
        "replay_story_journey_b": "한 달씩 돌아보기.",
        "replay_kicker_discovery": "새로 발견한 아티스트",
        "replay_kicker_journey": "당신의 음악 감상 여정",
        "replay_stat_new_artists": "새로운 아티스트",
        "replay_total_minutes": "총 감상 시간(분)",
        "replay_stat_hours": "시간",
        "replay_stat_per_day": "하루 평균",
        "replay_stat_busiest": "가장 많이 들은 날",
        "replay_kicker_top_artist": "가장 많이 들은 아티스트",
        "replay_share_of_listening": "전체 재생의 %1$d%%",
        "replay_persona_night_title": "밤의 탐험가",
        "replay_persona_night_desc": "세상이 조용해지고 음악이 더 크게 다가오는 밤에 가장 즐겁게 음악을 듣습니다.",
        "replay_persona_dreamer_title": "멜로디 몽상가",
        "replay_persona_dreamer_desc": "한 장소처럼 느껴지는 노래 속에서 차분하게 감정에 빠져듭니다.",
        "replay_persona_adventurer_title": "소리의 모험가",
        "replay_persona_adventurer_desc": "새로운 아티스트를 계속 찾아다니며 한 해의 음악은 언제나 다채롭습니다.",
        "replay_persona_rhythm_title": "리듬 탐구자",
        "replay_persona_rhythm_desc": "마음에 드는 리듬을 찾으면 계속 듣고 좋아하는 곡을 반복 재생합니다.",
        "replay_behavior_peak": "%1$s 무렵에 가장 활발함",
        "replay_behavior_night": "감상 시간의 %1$d%%가 밤에 이루어짐",
        "replay_behavior_repeat": "곡당 평균 %1$s회 재생",
        "replay_behavior_day": "가장 많이 들은 날은 %1$s",
        "replay_kicker_habits": "당신의 음악 감상 습관",
        "replay_stat_peak": "최다 감상 시간대",
        "replay_stat_plays": "재생 횟수",
        "replay_stat_songs": "곡",
        "replay_stat_artists": "아티스트",
        "replay_stat_night": "야간",
        "replay_stat_repeat": "곡당 재생 횟수",
        "webdav": "WebDAV",
        "webdav_server_url_hint": "https://cloud.example.com/remote.php/dav/files/user/Music",
        "smb": "SMB",
        "listen_together_ping": "%1$d ms",
        "listen_together_server_offline_dash": "—",
        "bit_perfect_mode_usb_android": "USB DAC",
        "bit_perfect_status_active": "%1$s · %2$s kHz · %3$d-bit",
        "loudness_gain_db": "%1$s dB",
        "loudness_lufs": "%1$s LUFS",
        "liquid_flow": "LiquidFlow",
        "spotify_import_hint": "open.spotify.com/playlist/…"
    }
}

def translatable_names(path: str) -> set:
    root = ET.fromstring(read(path))
    return {node.attrib["name"] for node in root
            if node.tag in ("string", "plurals", "string-array")
            and node.get("name") and node.get("translatable") != "false"}

base_names = translatable_names(STRINGS)
for qualifier, translations in LOCALE_TRANSLATIONS.items():
    locale_path = f"app/src/main/res/values-{qualifier}/strings.xml"
    locale_source = read(locale_path)
    existing = {node.get("name") for node in ET.fromstring(locale_source)}
    missing = base_names - translatable_names(locale_path)
    unknown = missing - translations.keys()
    if unknown:
        raise SystemExit(f"Missing reviewed translations for {qualifier}: {sorted(unknown)}")
    collisions = missing & existing
    if collisions:
        raise SystemExit(f"Non-translatable locale key collision in {qualifier}: {sorted(collisions)}")
    additions = "".join(
        f'    <string name="{key}">{escape(translations[key])}</string>\n'
        for key in sorted(missing)
    )
    if additions:
        replace_once(locale_path, "</resources>", additions + "</resources>")
    if base_names - translatable_names(locale_path):
        raise SystemExit(f"Locale coverage still incomplete for {qualifier}")
    print(f"FC locale coverage: {qualifier}: added {len(missing)} translations")

print("FC Spatial Audio integration applied; processor baseline and all patch anchors matched.")
