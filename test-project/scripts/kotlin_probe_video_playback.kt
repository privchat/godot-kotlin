package test.project

import godot.api.Texture2D
import godot.api.VideoStreamPlayback

class KotlinProbeVideoPlayback : VideoStreamPlayback() {
    private var textureId = 0L
    private var audioTrack = -1L
    private var position = 0.0
    private var pauseRequests = 0L
    private var channelRequests = 0L
    private var textureRequests = 0L

    fun kotlin_set_texture(id: Long) {
        textureId = id
    }

    fun kotlin_state(): String =
        "track=$audioTrack seeks=$position pauses=$pauseRequests channels=$channelRequests textures=$textureRequests"

    fun _stop() {}
    fun _is_playing(): Boolean = false

    fun _set_paused(paused: Boolean) {
        pauseRequests++
    }

    fun _get_length(): Double = 8.0
    fun _get_playback_position(): Double = position

    fun _seek(time: Double) {
        position = time
    }

    fun _set_audio_track(index: Long) {
        audioTrack = index
    }

    fun _get_texture(): Texture2D? {
        textureRequests++
        return if (textureId == 0L) null else Texture2D.wrap(textureId)
    }

    fun _get_channels(): Long {
        channelRequests++
        return 0L
    }

    fun _update(delta: Double) {}
}
