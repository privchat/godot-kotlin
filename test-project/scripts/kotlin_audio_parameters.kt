package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlayback
import godot.scripting.AudioStreamParameters
import godot.scripting.AudioStreamParameters.Default
import godot.scripting.AudioStreamParameters.Parameter

class KotlinAudioParameters : AudioStream() {
    private var calls = 0L
    private var mode = 0L
    private var playbackId = 0L

    fun kotlin_set_playback(id: Long) {
        playbackId = id
    }

    fun _instantiate_playback(): AudioStreamPlayback? =
        if (playbackId == 0L) null else AudioStreamPlayback.wrap(playbackId)

    fun kotlin_state(): String = "script=KotlinAudioParameters"
    fun kotlin_parameter_calls(): Long = calls

    fun kotlin_mode(value: Long) {
        mode = value
    }

    fun _get_parameter_list(): AudioStreamParameters {
        calls++
        val valid = listOf(
            Parameter("enabled", Default.Toggle(false)),
            Parameter("counter", Default.Integer(Long.MAX_VALUE)),
            Parameter("gain", Default.Decimal(0.125)),
            Parameter("label", Default.Text("行🎮")),
        )
        return AudioStreamParameters(when (mode) {
            1L -> valid + Parameter("counter", Default.Integer(0L))
            2L -> valid + Parameter("bad/path", Default.Toggle(true))
            3L -> valid + Parameter("nonfinite", Default.Decimal(Double.POSITIVE_INFINITY))
            4L -> valid + Parameter("oversize_text", Default.Text("x".repeat(4097)))
            5L -> List(65) { Parameter("value_$it", Default.Integer(it.toLong())) }
            6L -> listOf(Parameter("text", Default.Text("x".repeat(4096)))) +
                List(63) { Parameter("value_$it", Default.Integer(it.toLong())) }
            else -> valid
        })
    }
}
