package nl.nlalert.tv.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import nl.nlalert.tv.config.AppConfig
import kotlin.math.PI
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * Plays the international two-tone attention signal (a widely used alerting
 * convention, not an NL-Alert asset), synthesised on the fly so the app ships
 * no audio file. The tone sounds at most [AppConfig.ATTENTION_TONE_REPEATS]
 * times. While it plays the alarm stream is raised to
 * [AppConfig.ALERT_VOLUME_FRACTION] and restored afterwards, so the app never
 * leaves the TV's volume changed.
 */
class AttentionTone(context: Context) {

    private val appContext = context.applicationContext
    private val audio = appContext.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private var track: AudioTrack? = null
    private var previousVolume: Int? = null

    /** Raise the volume and play the whole (at most two-burst) signal once. */
    fun play() {
        if (track != null) return
        previousVolume = raiseAlarmVolume()
        val pcm = buildSignal()
        val t = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build(),
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build(),
            )
            .setBufferSizeInBytes(pcm.size * 2)
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()
        t.write(pcm, 0, pcm.size)
        t.play()
        track = t
    }

    /** Stop any playback and put the alarm volume back the way we found it. */
    fun stop() {
        track?.let {
            try {
                it.pause()
                it.flush()
                it.stop()
            } catch (_: IllegalStateException) {
            }
            it.release()
        }
        track = null
        restoreAlarmVolume()
    }

    private fun raiseAlarmVolume(): Int {
        val max = audio.getStreamMaxVolume(AudioManager.STREAM_ALARM)
        val current = audio.getStreamVolume(AudioManager.STREAM_ALARM)
        val target = (max * AppConfig.ALERT_VOLUME_FRACTION).roundToInt().coerceIn(0, max)
        try {
            audio.setStreamVolume(AudioManager.STREAM_ALARM, target, 0)
        } catch (_: SecurityException) {
        }
        return current
    }

    private fun restoreAlarmVolume() {
        val prev = previousVolume ?: return
        previousVolume = null
        try {
            audio.setStreamVolume(AudioManager.STREAM_ALARM, prev, 0)
        } catch (_: SecurityException) {
        }
    }

    /** One or more tone bursts, separated by a short silent gap. */
    private fun buildSignal(): ShortArray {
        val burst = burstSamples()
        val gapLen = (SAMPLE_RATE * AppConfig.ATTENTION_TONE_GAP_MS / 1000).toInt()
        val gap = ShortArray(gapLen)
        val repeats = AppConfig.ATTENTION_TONE_REPEATS.coerceAtLeast(1)
        val out = ShortArray(burst.size * repeats + gap.size * (repeats - 1))
        var pos = 0
        for (i in 0 until repeats) {
            burst.copyInto(out, pos)
            pos += burst.size
            if (i < repeats - 1) {
                gap.copyInto(out, pos)
                pos += gap.size
            }
        }
        return out
    }

    /** A single burst of the two summed sine tones, with click-free fades. */
    private fun burstSamples(): ShortArray {
        val n = (SAMPLE_RATE * AppConfig.ATTENTION_TONE_BURST_MS / 1000).toInt()
        val data = ShortArray(n)
        val fade = min(SAMPLE_RATE / 50, n / 2) // ~20 ms fade in/out
        val amp = 0.45 * Short.MAX_VALUE        // headroom so the summed tones never clip
        for (i in 0 until n) {
            val t = i.toDouble() / SAMPLE_RATE
            val s = (
                sin(2 * PI * AppConfig.ATTENTION_TONE_HZ_LOW * t) +
                    sin(2 * PI * AppConfig.ATTENTION_TONE_HZ_HIGH * t)
                ) * amp
            val env = when {
                i < fade -> i.toDouble() / fade
                i >= n - fade -> (n - i).toDouble() / fade
                else -> 1.0
            }
            data[i] = (s * env).roundToInt().coerceIn(-32768, 32767).toShort()
        }
        return data
    }

    companion object {
        private const val SAMPLE_RATE = 44_100
    }
}
