package test.project

import godot.api.AudioStreamPlayback
import godot.api.Thread
import godot.scripting.StringName

class KotlinProbeAudioPlayback : AudioStreamPlayback() {
    fun kotlin_state(): String = "script=KotlinProbeAudioPlayback"

    private var position = 0.0
    private var playing = false
    private var starts = 0L
    private var stops = 0L
    private var seeks = 0L
    private var loopCount = 3L
    private var parameterCalls = 0L
    private var enabled = false
    private var counter = 0L
    private var gain = 0.0
    private var label: String? = null

    fun _set_parameter(name: StringName, value: Any?) {
        if (!Thread.isMainThread()) return
        parameterCalls++
        when (name.text) {
            "enabled" -> if (value is Boolean) enabled = value
            "counter" -> if (value is Long) counter = value
            "gain" -> if (value is Double && value.isFinite()) gain = value
            "label" -> if (value == null || value is String) label = value as String?
        }
    }

    fun kotlin_parameter_state(): String =
        "calls=$parameterCalls enabled=$enabled counter=$counter gain=$gain label=$label"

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
