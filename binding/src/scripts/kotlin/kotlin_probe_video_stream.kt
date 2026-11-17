package test.project

import godot.api.VideoStream
import godot.api.VideoStreamPlayback

class KotlinProbeVideoStream : VideoStream() {
    fun kotlin_state(): String = "script=KotlinProbeVideoStream"

    private var playbackId = 0L
    private var requests = 0L

    fun kotlin_set_playback(id: Long) {
        playbackId = id
    }

    fun kotlin_playback_requests(): Long = requests

    fun _instantiate_playback(): VideoStreamPlayback? {
        requests++
        return if (playbackId == 0L) null else VideoStreamPlayback.wrap(playbackId)
    }
}
