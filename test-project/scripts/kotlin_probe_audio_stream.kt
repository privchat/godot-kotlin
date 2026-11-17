package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlayback

class KotlinProbeAudioStream : AudioStream() {
    fun kotlin_state(): String = "script=KotlinProbeAudioStream"

    private var playbackId = 0L

    fun kotlin_set_playback(id: Long) {
        playbackId = id
    }

    fun _instantiate_playback(): AudioStreamPlayback? =
        if (playbackId == 0L) null else AudioStreamPlayback.wrap(playbackId)

    fun _get_length(): Double = 12.5
    fun _is_monophonic(): Boolean = true
}
