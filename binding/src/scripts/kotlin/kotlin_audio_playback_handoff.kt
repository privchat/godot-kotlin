package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlayback
import godot.api.AudioStreamWAV
import godot.scripting.AudioPlaybackHandoff

private var sharedPlayback: AudioStreamPlayback? = null

class KotlinAudioPlaybackHandoff : AudioStream() {
    private var source: AudioStreamWAV? = null
    private var reuse = false

    fun configure(stream: AudioStreamWAV) {
        source = stream
    }

    fun configure_handoff(reusePrepared: Boolean) {
        reuse = reusePrepared
    }

    fun hold_owned(): AudioStreamPlayback? = source?.instantiatePlayback(this).also { sharedPlayback = it }

    fun hold_borrowed(playback: AudioStreamPlayback) {
        sharedPlayback = playback
    }

    fun _instantiate_playback(): AudioPlaybackHandoff? {
        val playback = if (reuse) sharedPlayback else source?.instantiatePlayback(this)
        return playback?.let(::AudioPlaybackHandoff)
    }
}
