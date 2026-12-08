package test.project

import godot.api.AudioStreamRandomizer
import godot.scripting.Node

class KotlinRandomizerNullStreams : Node() {
    fun insert_blank(randomizer: AudioStreamRandomizer) = randomizer.addStream(1, null, 0.5)

    fun clear_stream(randomizer: AudioStreamRandomizer, index: Long) = randomizer.setStream(index, null)

    fun reject_overwide(randomizer: AudioStreamRandomizer): Boolean {
        val offset = 1L shl 32
        return runCatching { randomizer.addStream(offset + 1, null, 0.5) }.exceptionOrNull() is IllegalArgumentException &&
            runCatching { randomizer.setStream(offset + 2, null) }.exceptionOrNull() is IllegalArgumentException
    }
}
