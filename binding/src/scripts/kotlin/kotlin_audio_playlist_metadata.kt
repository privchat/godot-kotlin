package test.project

import godot.api.AudioStream
import godot.api.Thread

class KotlinAudioPlaylistMetadata : AudioStream() {
    private var bpm = 0.0
    private var beats = 0
    private var duration = 0.0
    private val calls = mutableListOf<String>()

    fun kotlin_state(): String = "script=KotlinAudioPlaylistMetadata"

    fun kotlin_configure_metadata(bpm: Double, beats: Int, duration: Double) {
        this.bpm = bpm
        this.beats = beats
        this.duration = duration
        calls.clear()
    }

    fun kotlin_metadata_trace(): String = calls.joinToString(",")

    // This fixture records only the synchronous playlist length query on the main thread.
    fun _get_bpm(): Double {
        if (!Thread.isMainThread()) return 0.0
        calls.add("bpm")
        return bpm
    }

    fun _get_beat_count(): Int {
        if (!Thread.isMainThread()) return 0
        calls.add("beats")
        return beats
    }

    fun _get_length(): Double {
        if (!Thread.isMainThread()) return 0.0
        calls.add("length")
        return duration
    }
}
