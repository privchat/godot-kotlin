package test.project

import godot.api.Texture2D
import godot.api.Thread
import godot.api.VideoStreamPlayback
import godot.scripting.PackedFloat32Array
import godot.scripting.mixAudio

class KotlinProbeVideoPlayback : VideoStreamPlayback() {
    private var audioChannels = 0L
    private var mixRateRequests = 0L
    private var fixtureMixRate = 24000L
    private var textureId = 0L
    private var audioTrack = -1L
    private var position = 0.0
    private var length = 8.0
    private var pauseRequests = 0L
    private var channelRequests = 0L
    private var textureRequests = 0L
    private var remainingUpdates = 0L
    private var updates = 0L
    private var zeroDelta = true
    private var updatesPerPlay = 0L
    private var plays = 0L
    private var firstDeltaZero = false
    private var laterDeltasPositive = true

    fun kotlin_enable_audio() {
        audioChannels = 1L
    }

    fun kotlin_set_audio_channels(value: Long) {
        audioChannels = value
    }

    fun kotlin_mix_rate_requests(): Long = mixRateRequests

    fun kotlin_set_fixture_mix_rate(value: Long) {
        fixtureMixRate = value
    }

    fun kotlin_submit_fixture_audio(): Long =
        mixAudio(3, PackedFloat32Array(listOf(0.75f, 0.125f, -0.125f, 0.5f)), 1)

    fun kotlin_submit_empty_audio(): Long = mixAudio(0, PackedFloat32Array(emptyList()))

    fun kotlin_set_texture(id: Long) {
        textureId = id
    }

    fun kotlin_state(): String =
        "script=KotlinProbeVideoPlayback track=$audioTrack seeks=$position pauses=$pauseRequests channels=$channelRequests textures=$textureRequests"

    fun kotlin_arm_updates(count: Long) {
        remainingUpdates = count
    }

    fun kotlin_update_state(): String = "updates=$updates zero_delta=$zeroDelta"

    fun kotlin_prepare_scheduled(count: Long) {
        updatesPerPlay = count
    }

    fun kotlin_scheduled_updates(): Long = updates

    fun kotlin_scheduled_state(): String =
        "plays=$plays updates=$updates first_zero=$firstDeltaZero later_positive=$laterDeltasPositive"

    fun _play() {
        plays++
        remainingUpdates = updatesPerPlay
    }

    fun _stop() {
        remainingUpdates = 0L
    }

    // VideoStreamPlayer also asks from its audio thread. This fixture is silent and
    // leaves playback state exclusively on the main thread.
    fun _is_playing(): Boolean = Thread.isMainThread() && remainingUpdates > 0L

    fun _set_paused(paused: Boolean) {
        pauseRequests++
    }

    fun kotlin_set_fixture_length(value: Double) {
        length = value
    }

    fun _get_length(): Double = length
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
        return audioChannels
    }

    fun _get_mix_rate(): Long {
        mixRateRequests++
        return fixtureMixRate
    }

    fun _update(delta: Double) {
        if (updates == 0L) firstDeltaZero = delta == 0.0
        else laterDeltasPositive = laterDeltasPositive && delta.isFinite() && delta > 0.0
        updates++
        zeroDelta = zeroDelta && delta == 0.0
        remainingUpdates--
    }
}
