package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlayback
import godot.api.Thread

class KotlinAudioPlaylistMetadata : AudioStream() {
    private var bpm = 0.0
    private var beats = 0L
    private var duration = 0.0
    private var barBeats = 0L
    private var playbackId = 0L
    private val calls = mutableListOf<String>()

    fun kotlin_state(): String = "script=KotlinAudioPlaylistMetadata"

    fun kotlin_configure_metadata(bpm: Double, beats: Long, duration: Double) {
        this.bpm = bpm
        this.beats = beats
        this.duration = duration
        calls.clear()
    }

    fun kotlin_metadata_trace(): String = calls.joinToString(",")

    fun kotlin_configure_bar(beats: Long, playbackId: Long) {
        bpm = 120.0
        barBeats = beats
        this.playbackId = playbackId
        calls.clear()
    }

    fun _instantiate_playback(): AudioStreamPlayback? =
        if (Thread.isMainThread() && playbackId != 0L) AudioStreamPlayback.wrap(playbackId) else null

    fun _get_bar_beats(): Long {
        if (!Thread.isMainThread()) return 0L
        calls.add("bar")
        return barBeats
    }

    // The fixture records only synchronous queries on the main thread.
    fun _get_bpm(): Double {
        if (!Thread.isMainThread()) return 0.0
        calls.add("bpm")
        return bpm
    }

    fun _get_beat_count(): Long {
        if (!Thread.isMainThread()) return 0L
        calls.add("beats")
        return beats
    }

    fun _get_length(): Double {
        if (!Thread.isMainThread()) return 0.0
        calls.add("length")
        return duration
    }
}
