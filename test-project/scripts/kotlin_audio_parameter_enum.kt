package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlayback
import godot.scripting.AudioStreamParameters
import godot.scripting.AudioStreamParameters.Default
import godot.scripting.AudioStreamParameters.EnumChoices
import godot.scripting.AudioStreamParameters.Parameter
import godot.scripting.Tool

@Tool
class KotlinAudioParameterEnum : AudioStream() {
    private var playback = 0L
    private var schemaCase = 0L

    fun set_playback(id: Long) { playback = id }
    fun configure(value: Long) { schemaCase = value }

    fun _instantiate_playback(): AudioStreamPlayback? =
        if (playback == 0L) null else AudioStreamPlayback.wrap(playback)

    fun _get_parameter_list(): AudioStreamParameters {
        val labels = when (schemaCase) {
            1L -> listOf("Off", "Off")
            2L -> listOf("Off", "Explorer,Value")
            5L -> emptyList()
            else -> listOf("Off", "Explore", "战斗")
        }
        val default = when (schemaCase) {
            3L -> Default.Text("wrong")
            4L -> Default.Integer(4)
            else -> Default.Integer(1)
        }
        return AudioStreamParameters(listOf(
            Parameter("enabled", Default.Toggle(true)),
            Parameter("mode", default, EnumChoices(labels)),
        ))
    }
}
