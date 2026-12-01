package test.project

import godot.api.AudioStreamPlayback

class KotlinProbeAudioPlayback : AudioStreamPlayback() {
    fun kotlin_state(): String = "script=KotlinProbeAudioPlayback"

    private var position = 0.0
    private var playing = false
    private var starts = 0L
    private var stops = 0L
    private var seeks = 0L
    private var loopCount = 3L

    fun _start(fromPos: Double) {
        position = fromPos
        playing = true
        starts++
    }

    fun _stop() {
        playing = false
        stops++
    }

    fun _seek(time: Double) {
        position = time
        seeks++
    }

    fun _is_playing(): Boolean = playing
    fun _get_playback_position(): Double = position
    fun _get_loop_count(): Long = loopCount

    fun kotlin_set_loop_count(value: Long) {
        loopCount = value
    }

    fun kotlin_call_counts(): String = "starts=$starts stops=$stops seeks=$seeks"
}
