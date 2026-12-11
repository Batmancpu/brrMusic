package com.music.zenith.playback

import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.common.util.UnstableApi
import com.music.zenith.playback.audio.AudioBlock
import com.music.zenith.playback.audio.FloatAudioProcessor
import com.music.zenith.playback.audio.PcmBoundary
import java.nio.ByteOrder
import kotlin.math.roundToInt

/**
 * Cheap stand-in for "spatial audio": widens the mid/side image and mixes in
 * a short, low-passed cross-feed between channels — the same trick most
 * consumer virtual-surround plugins use. O(1) per sample, no FFT or
 * convolution, so it costs nothing worth measuring on a phone CPU.
 *
 * Exists because the platform [android.media.audiofx.Virtualizer] produced no
 * audible difference on the reference device — likely swallowed by the OEM's
 * own audio effect chain — so this runs inside ExoPlayer's own audio
 * processor pipeline instead, where nothing else can intercept it.
 */
@UnstableApi
class SpatialAudioProcessor : BaseAudioProcessor() {

    @Volatile
    var enabled: Boolean = false

    @Volatile
    var currentTrackId: String? = null
        private set

    @Volatile
    var currentTitle: String = ""
        private set

    @Volatile
    var currentArtist: String = ""
        private set

    @Volatile
    var onProfileReady: ((String, String, String, SpatialAudioProfile) -> Unit)? = null

    private class ProfileAccumulator(
        val trackId: String,
        var title: String,
        var artist: String,
        var sampleRateHz: Int,
        var lowpassAlpha: Double,
        var targetFrames: Long,
    ) {
        var frames = 0L
        var leftSquared = 0.0
        var rightSquared = 0.0
        var cross = 0.0
        var midSquared = 0.0
        var sideSquared = 0.0
        var lowMidSquared = 0.0
        var lowSideSquared = 0.0
        var highFrequencySquared = 0.0
        var totalEnergy = 0.0
        var peakAmplitude = 0.0
        var lowLeft = 0.0
        var lowRight = 0.0
        var nextFrameOffset = 0
        var completed = false
    }

    @Volatile
    private var profileAccumulator: ProfileAccumulator? = null

    @Volatile
    private var profileLearningAllowed: Boolean = true

    @Volatile
    var learningEnabled: Boolean = true
        set(value) {
            field = value
            if (!value) {
                profileAccumulator = null
            } else if (profileAccumulator == null && profileLearningAllowed) {
                val id = currentTrackId
                if (id != null) {
                    val rate = sampleRate.takeIf { it > 0 } ?: FALLBACK_SAMPLE_RATE
                    val analysisRate = analysisSampleRate(rate)
                    profileAccumulator = ProfileAccumulator(
                        id, currentTitle, currentArtist, analysisRate, lowpassAlpha(analysisRate),
                        analysisRate.toLong() * PROFILE_SECONDS,
                    )
                }
            }
        }

    /** Context belongs to this processor/player, not the session player. */
    fun setTrackContext(
        trackId: String?,
        title: String?,
        artist: String?,
        allowProfile: Boolean = true,
    ) {
        val id = trackId?.takeIf { it.isNotBlank() }
        profileLearningAllowed = allowProfile
        if (id == currentTrackId) {
            currentTitle = title.orEmpty()
            currentArtist = artist.orEmpty()
            if (!allowProfile || !learningEnabled) {
                profileAccumulator = null
            } else if (profileAccumulator == null && id != null) {
                profileAccumulator = newProfileAccumulator(id, currentTitle, currentArtist)
            } else {
                profileAccumulator?.takeIf { !it.completed }?.let {
                    it.title = currentTitle
                    it.artist = currentArtist
                }
            }
            return
        }
        currentTrackId = id
        currentTitle = title.orEmpty()
        currentArtist = artist.orEmpty()
        profileAccumulator = if (id == null || !learningEnabled || !allowProfile) {
            null
        } else {
            newProfileAccumulator(id, currentTitle, currentArtist)
        }
    }

    private fun newProfileAccumulator(id: String, title: String, artist: String): ProfileAccumulator {
        val sourceRate = sampleRate.takeIf { it > 0 } ?: FALLBACK_SAMPLE_RATE
        val analysisRate = analysisSampleRate(sourceRate)
        return ProfileAccumulator(
            id, title, artist, analysisRate, lowpassAlpha(analysisRate),
            analysisRate.toLong() * PROFILE_SECONDS,
        )
    }

    /** 6 kHz analysis at 48 kHz source: enough for mix texture, 8x fewer samples. */
    private fun analysisSampleRate(sourceRate: Int): Int =
        (sourceRate / PROFILE_SAMPLE_STRIDE).coerceAtLeast(1)

    private fun lowpassAlpha(rate: Int): Double =
        1.0 - kotlin.math.exp(-2.0 * kotlin.math.PI * LOWPASS_HZ / rate.toDouble())

    /**
     * Feature sampling is intentionally decimated. The audio thread performs
     * one lightweight profile update per eight frames, not a second full-rate
     * analysis pass; the DSP output loop remains unchanged.
     */
    private fun observeFloatSamples(block: AudioBlock) {
        if (!learningEnabled || !profileLearningAllowed) return
        val accumulator = profileAccumulator ?: return
        if (accumulator.completed || accumulator.frames >= accumulator.targetFrames) return
        val availableFrames = minOf(block.frameCount, block.samples.size / 2)
        var frame = accumulator.nextFrameOffset
        while (frame < availableFrames && accumulator.frames < accumulator.targetFrames) {
            val index = frame * 2
            observeFrame(accumulator, block.samples[index].toDouble(), block.samples[index + 1].toDouble())
            frame += PROFILE_SAMPLE_STRIDE
        }
        accumulator.nextFrameOffset = (frame - availableFrames).coerceAtLeast(0)
        finishProfile(accumulator)
    }

    private fun observePcm16Samples(input: java.nio.ByteBuffer) {
        if (!learningEnabled || !profileLearningAllowed) return
        val accumulator = profileAccumulator ?: return
        if (accumulator.completed || accumulator.frames >= accumulator.targetFrames) return
        val start = input.position()
        val availableFrames = input.remaining() / BYTES_PER_FRAME
        var frame = accumulator.nextFrameOffset
        val scale = 1.0 / 32768.0
        while (frame < availableFrames && accumulator.frames < accumulator.targetFrames) {
            val offset = start + frame * BYTES_PER_FRAME
            observeFrame(accumulator, input.getShort(offset).toDouble() * scale,
                input.getShort(offset + 2).toDouble() * scale)
            frame += PROFILE_SAMPLE_STRIDE
        }
        accumulator.nextFrameOffset = (frame - availableFrames).coerceAtLeast(0)
        finishProfile(accumulator)
    }

    private fun observeFrame(accumulator: ProfileAccumulator, left: Double, right: Double) {
        val mid = (left + right) * 0.5
        val side = (left - right) * 0.5
        accumulator.leftSquared += left * left
        accumulator.rightSquared += right * right
        accumulator.cross += left * right
        accumulator.midSquared += mid * mid
        accumulator.sideSquared += side * side

        // One-pole low-pass is used only for the fingerprint; samples are untouched.
        accumulator.lowLeft += accumulator.lowpassAlpha * (left - accumulator.lowLeft)
        accumulator.lowRight += accumulator.lowpassAlpha * (right - accumulator.lowRight)
        val lowMid = (accumulator.lowLeft + accumulator.lowRight) * 0.5
        val lowSide = (accumulator.lowLeft - accumulator.lowRight) * 0.5
        accumulator.lowMidSquared += lowMid * lowMid
        accumulator.lowSideSquared += lowSide * lowSide
        val highLeft = left - accumulator.lowLeft
        val highRight = right - accumulator.lowRight
        accumulator.highFrequencySquared += (highLeft * highLeft + highRight * highRight) * 0.5
        accumulator.totalEnergy += (left * left + right * right) * 0.5
        accumulator.peakAmplitude = maxOf(accumulator.peakAmplitude, kotlin.math.abs(left), kotlin.math.abs(right))
        accumulator.frames++
    }

    private fun finishProfile(accumulator: ProfileAccumulator) {
        if (accumulator.completed || accumulator.frames < accumulator.targetFrames) return
        accumulator.completed = true
        if (profileAccumulator === accumulator) profileAccumulator = null

        val frames = accumulator.frames.toDouble()
        val rms = kotlin.math.sqrt((accumulator.leftSquared + accumulator.rightSquared) / (2.0 * frames))
        if (!rms.isFinite() || rms < SpatialAudioProfile.MIN_RMS) return
        val width = kotlin.math.sqrt(accumulator.sideSquared / (accumulator.midSquared + EPSILON)).coerceIn(0.0, 20.0)
        val correlation = (accumulator.cross /
            kotlin.math.sqrt(accumulator.leftSquared * accumulator.rightSquared + EPSILON)).coerceIn(-1.0, 1.0)
        val lowSide = kotlin.math.sqrt(accumulator.lowSideSquared /
            (accumulator.lowMidSquared + EPSILON)).coerceIn(0.0, 20.0)
        val highFrequency = (accumulator.highFrequencySquared /
            (accumulator.totalEnergy + EPSILON)).coerceIn(0.0, 1.0)
        val crestFactor = (accumulator.peakAmplitude / rms.coerceAtLeast(EPSILON)).coerceIn(0.0, 100.0)
        val profile = SpatialAudioProfile(
            sampleRateHz = accumulator.sampleRateHz,
            frameCount = accumulator.frames,
            stereoWidth = width.toFloat(),
            channelCorrelation = correlation.toFloat(),
            lowFrequencySideRatio = lowSide.toFloat(),
            highFrequencyRatio = highFrequency.toFloat(),
            crestFactor = crestFactor.toFloat(),
            rms = rms.toFloat(),
        )
        if (profile.isUsable) {
            val callback = onProfileReady
            if (callback != null) {
                val trackId = accumulator.trackId
                val title = accumulator.title
                val artist = accumulator.artist
                PROFILE_DISPATCH.execute { callback(trackId, title, artist, profile) }
            }
        }
    }

    /**
     * Wet/dry blend: 0 = untouched, 1 = fully widened. Ramps toward [enabled]
     * over [RAMP_MS] so a mid-song toggle doesn't click. Audio thread only.
     */
    private var mix = 0f
    private var limiterGain = 1f
    private val peakCeiling = 0.98f
    @Volatile var delegatePeakProtection = false
    /** Only read on the audio thread, including during the 300ms off ramp. */
    val isRenderingWet: Boolean get() = enabled || mix > 0f

    /** After a flush the blend jumps straight to its target instead of ramping. */
    private var snapMix = true

    /** How much wider the stereo image gets. 1.0 = untouched. */
    private val widthGain = 2.0f

    /** Makeup attenuation after widening, so the wider side energy doesn't clip. */
    private val outputGain = 0.86f

    /** How much of the delayed, low-passed opposite channel gets mixed back in. */
    private val crossfeedGain = 0.16f

    /** One-pole lowpass factor applied to the cross-fed signal — dulls it, like a far ear would. */
    private var lowpassCoeff = 0.3f

    private var sampleRate: Int = 0
    private var channelCount: Int = 0

    private var delayLeft = FloatArray(0)
    private var delayRight = FloatArray(0)
    private var delayIndex = 0
    private var lowpassLeft = 0f
    private var lowpassRight = 0f
    private var bassSideLow = 0f
    private var bassSideAlpha = 0f

    /**
     * Configures the Float32 DSP engine for [sampleRate] and [channelCount].
     */
    fun configure(sampleRate: Int, channelCount: Int) {
        this.sampleRate = sampleRate
        this.channelCount = channelCount
        if (sampleRate > 0) {
            // Stable cutoff in Hz across 44.1, 48 and 96 kHz outputs.
            lowpassCoeff = (1.0 - kotlin.math.exp(
                -2.0 * kotlin.math.PI * 1600.0 / sampleRate.toDouble()
            )).toFloat()
            bassSideAlpha = (1.0 - kotlin.math.exp(
                -2.0 * kotlin.math.PI * 140.0 / sampleRate.toDouble()
            )).toFloat()
            profileAccumulator?.takeIf { it.frames == 0L }?.let {
                val analysisRate = analysisSampleRate(sampleRate)
                it.sampleRateHz = analysisRate
                it.lowpassAlpha = lowpassAlpha(analysisRate)
                it.targetFrames = analysisRate.toLong() * PROFILE_SECONDS
            }
        }
        if (channelCount != 2 || sampleRate <= 0) {
            delayLeft = FloatArray(0)
            delayRight = FloatArray(0)
            delayIndex = 0
            lowpassLeft = 0f
            lowpassRight = 0f
        bassSideLow = 0f
            return
        }
        val delaySamples = (sampleRate * DELAY_MS / 1000f)
            .roundToInt()
            .coerceAtLeast(1)
        if (delayLeft.size != delaySamples) {
            delayLeft = FloatArray(delaySamples)
            delayRight = FloatArray(delaySamples)
        }
        onFlush()
    }

    /**
     * Processes interleaved Float32 audio samples in [block] in-place.
     * Preserves dynamic headroom without clamping to [-1.0f, +1.0f].
     */
    fun process(block: AudioBlock) {
        if (block.frameCount == 0) return
        if (block.channelCount != 2) return // Spatial widening only applies to stereo

        val delaySize = delayLeft.size
        if (delaySize == 0) return

        val target = if (enabled) 1f else 0f
        if (snapMix) {
            mix = target
            snapMix = false
        }
        if (mix == 0f && target == 0f) {
            limiterGain = 1f
            observeFloatSamples(block)
            return
        }
        val step = rampStep()
        val releaseStep = limiterReleaseStep()

        val profile = profileAccumulator?.takeIf {
            learningEnabled && profileLearningAllowed &&
                !it.completed && it.frames < it.targetFrames
        }
        var profileFrameOffset = profile?.nextFrameOffset ?: 0
        val totalSamples = block.frameCount * 2
        var idx = 0
        var dIdx = delayIndex
        var lpL = lowpassLeft
        var lpR = lowpassRight
        var sideLow = bassSideLow

        while (idx < totalSamples) {
            val left = block.samples[idx]
            val right = block.samples[idx + 1]

            if (profile != null && profile.frames < profile.targetFrames) {
                if (profileFrameOffset == 0) {
                    observeFrame(profile, left.toDouble(), right.toDouble())
                    profileFrameOffset = PROFILE_SAMPLE_STRIDE
                }
                profileFrameOffset--
            }

            val mid = (left + right) * 0.5f
            val side = (left - right) * 0.5f
            sideLow += bassSideAlpha * (side - sideLow)
            // Unity base side, widen only above the low-frequency side shelf.
            val widenedSide = side + (side - sideLow) * (widthGain * outputGain - 1f)

            val delayedRight = delayRight[dIdx]
            val delayedLeft = delayLeft[dIdx]
            lpL += lowpassCoeff * (delayedRight - lpL)
            lpR += lowpassCoeff * (delayedLeft - lpR)
            // Remove the common-mode contribution: mono/center is not colored.
            val crossSide = (lpL - lpR) * (0.5f * crossfeedGain)
            val widenedLeft = mid + widenedSide + crossSide
            val widenedRight = mid - widenedSide - crossSide

            delayLeft[dIdx] = left
            delayRight[dIdx] = right
            dIdx++
            if (dIdx == delaySize) dIdx = 0

            if (mix < target) mix = minOf(target, mix + step)
            else if (mix > target) mix = maxOf(target, mix - step)
            val wetLeft = widenedLeft
            val wetRight = widenedRight

            // Headroom is preserved: no clamping to [-1.0f, +1.0f]
            val mixedLeft = if (mix >= 1f) wetLeft else left + (wetLeft - left) * mix
            val mixedRight = if (mix >= 1f) wetRight else right + (wetRight - right) * mix
            if (delegatePeakProtection) {
                // LoudnessProcessor catches the fully shaped Float32 result.
                block.samples[idx] = mixedLeft
                block.samples[idx + 1] = mixedRight
            } else {
                val peak = maxOf(kotlin.math.abs(mixedLeft), kotlin.math.abs(mixedRight))
                val required = if (mix > 0f && peak > peakCeiling) peakCeiling / peak else 1f
                limiterGain = if (required < limiterGain) required else minOf(1f, limiterGain + releaseStep)
                block.samples[idx] = mixedLeft * limiterGain
                block.samples[idx + 1] = mixedRight * limiterGain
            }
            idx += 2
        }

        delayIndex = dIdx
        lowpassLeft = lpL
        lowpassRight = lpR
        bassSideLow = sideLow
        if (profile != null) {
            profile.nextFrameOffset = profileFrameOffset
            finishProfile(profile)
        }
    }

    /**
     * Stereo 16-bit only: the widening is written in terms of a left and a
     * right sample, and there is no mid/side of a mono voice note or of a 5.1
     * mix to widen.
     *
     * Bowing out with [AudioProcessor.AudioFormat.NOT_SET] rather than an
     * [AudioProcessor.UnhandledAudioFormatException] is what keeps those
     * tracks playable at all.
     * [DefaultAudioSink][androidx.media3.exoplayer.audio.DefaultAudioSink]
     * configures every processor in its chain whether or not the effect is
     * switched on, and a throw from any
     * of them fails the whole sink — the renderer dies with
     * "MediaCodecAudioRenderer error" before a sample is written. NOT_SET
     * means "inactive for this format" and the chain routes around this
     * processor instead.
     *
     * Nothing from YouTube is anything but stereo, so this only ever showed
     * itself on files from the device: every mono or multichannel track in the
     * local library failed to play while downloads were fine.
     */
    override fun onConfigure(inputAudioFormat: AudioProcessor.AudioFormat): AudioProcessor.AudioFormat {
        if (inputAudioFormat.encoding != C.ENCODING_PCM_16BIT || inputAudioFormat.channelCount != 2) {
            return AudioProcessor.AudioFormat.NOT_SET
        }
        configure(inputAudioFormat.sampleRate, inputAudioFormat.channelCount)
        return inputAudioFormat
    }

    override fun onFlush() {
        snapMix = true
        limiterGain = 1f
        delayLeft.fill(0f)
        delayRight.fill(0f)
        delayIndex = 0
        lowpassLeft = 0f
        lowpassRight = 0f
        bassSideLow = 0f
    }

    override fun onReset() {
        limiterGain = 1f
        delayLeft = FloatArray(0)
        delayRight = FloatArray(0)
        delayIndex = 0
        lowpassLeft = 0f
        lowpassRight = 0f
        bassSideLow = 0f
        channelCount = 0
        sampleRate = 0
    }

    override fun queueInput(inputBuffer: java.nio.ByteBuffer) {
        inputBuffer.order(ByteOrder.nativeOrder())
        val frameCount = inputBuffer.remaining() / BYTES_PER_FRAME
        if (frameCount == 0) return
        val outputBuffer = replaceOutputBuffer(frameCount * BYTES_PER_FRAME)

        val target = if (enabled) 1f else 0f
        if (snapMix) {
            mix = target
            snapMix = false
        }
        if (mix == 0f && target == 0f) {
            limiterGain = 1f
            observePcm16Samples(inputBuffer)
            outputBuffer.put(inputBuffer)
            outputBuffer.flip()
            return
        }
        val step = rampStep()
        val releaseStep = limiterReleaseStep()

        inputBuffer.order(ByteOrder.nativeOrder())
        outputBuffer.order(ByteOrder.nativeOrder())

        val delaySize = delayLeft.size
        if (delaySize == 0) {
            outputBuffer.put(inputBuffer)
            outputBuffer.flip()
            return
        }

        var dIdx = delayIndex
        var lpL = lowpassLeft
        var lpR = lowpassRight
        var sideLow = bassSideLow
        val invScale = 1.0f / 32768.0f
        val profile = profileAccumulator?.takeIf {
            learningEnabled && profileLearningAllowed &&
                !it.completed && it.frames < it.targetFrames
        }
        var profileFrameOffset = profile?.nextFrameOffset ?: 0

        repeat(frameCount) {
            val left = inputBuffer.short.toFloat() * invScale
            val right = inputBuffer.short.toFloat() * invScale

            if (profile != null && profile.frames < profile.targetFrames) {
                if (profileFrameOffset == 0) {
                    observeFrame(profile, left.toDouble(), right.toDouble())
                    profileFrameOffset = PROFILE_SAMPLE_STRIDE
                }
                profileFrameOffset--
            }

            val mid = (left + right) * 0.5f
            val side = (left - right) * 0.5f
            sideLow += bassSideAlpha * (side - sideLow)
            // Unity base side, widen only above the low-frequency side shelf.
            val widenedSide = side + (side - sideLow) * (widthGain * outputGain - 1f)

            val delayedRight = delayRight[dIdx]
            val delayedLeft = delayLeft[dIdx]
            lpL += lowpassCoeff * (delayedRight - lpL)
            lpR += lowpassCoeff * (delayedLeft - lpR)
            // Remove the common-mode contribution: mono/center is not colored.
            val crossSide = (lpL - lpR) * (0.5f * crossfeedGain)
            val widenedLeft = mid + widenedSide + crossSide
            val widenedRight = mid - widenedSide - crossSide

            delayLeft[dIdx] = left
            delayRight[dIdx] = right
            dIdx++
            if (dIdx == delaySize) dIdx = 0

            if (mix < target) mix = minOf(target, mix + step)
            else if (mix > target) mix = maxOf(target, mix - step)
            val wetLeft = widenedLeft
            val wetRight = widenedRight
            val outLeft = if (mix >= 1f) wetLeft else left + (wetLeft - left) * mix
            val outRight = if (mix >= 1f) wetRight else right + (wetRight - right) * mix
            val peak = maxOf(kotlin.math.abs(outLeft), kotlin.math.abs(outRight))
            val required = if (mix > 0f && peak > peakCeiling) peakCeiling / peak else 1f
            limiterGain = if (required < limiterGain) required else minOf(1f, limiterGain + releaseStep)
            outputBuffer.putShort(PcmBoundary.clamp16FromFloat(outLeft * limiterGain))
            outputBuffer.putShort(PcmBoundary.clamp16FromFloat(outRight * limiterGain))
        }
        delayIndex = dIdx
        lowpassLeft = lpL
        lowpassRight = lpR
        bassSideLow = sideLow
        if (profile != null) {
            profile.nextFrameOffset = profileFrameOffset
            finishProfile(profile)
        }

        outputBuffer.flip()
    }

    /** Per-sample [mix] increment: a full 0 to 1 swing takes [RAMP_MS]. */
    private fun rampStep(): Float =
        if (sampleRate > 0) 1000f / (sampleRate * RAMP_MS) else 1f

    private fun limiterReleaseStep(): Float =
        if (sampleRate > 0) 1000f / (sampleRate * 250f) else 1f

    private companion object {
        // One background worker shared by both crossfade processors; tasks are bounded.
        private val PROFILE_DISPATCH = java.util.concurrent.ThreadPoolExecutor(
            1, 1, 0L, java.util.concurrent.TimeUnit.MILLISECONDS,
            java.util.concurrent.ArrayBlockingQueue<Runnable>(32),
            java.util.concurrent.ThreadFactory { task ->
                Thread(task, "FC-SpatialProfile").apply { isDaemon = true }
            },
            java.util.concurrent.ThreadPoolExecutor.DiscardPolicy(),
        ).apply { prestartAllCoreThreads() }
        const val BYTES_PER_FRAME = 4 // stereo, 16-bit
        const val DELAY_MS = 12
        const val RAMP_MS = 300f
        const val PROFILE_SECONDS = 8L
        const val FALLBACK_SAMPLE_RATE = 48_000
        const val PROFILE_SAMPLE_STRIDE = 8
        const val LOWPASS_HZ = 120.0
        const val EPSILON = 1.0e-12
    }
}
