package test.project

import godot.api.AnimationNodeExtension
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array

class KotlinAnimationExtension : AnimationNodeExtension() {
    private var readPlayback = false

    fun kotlin_state(): String = "script=KotlinAnimationExtension playback=$readPlayback"

    fun _process_animation_node(playbackInfo: PackedFloat64Array, testOnly: Boolean): PackedFloat32Array {
        val info = playbackInfo.values
        if (!testOnly && info.size == 8 && info[1] == 0.125 && info[7] == 1.0) {
            readPlayback = true
        }
        // NodeTimeInfo: length, position, delta, loop mode, will end, is infinite.
        return PackedFloat32Array(listOf(3.5f, 1.25f, 0.125f, 0.0f, 0.0f, 0.0f))
    }

    fun kotlin_echo_float32(value: PackedFloat32Array): PackedFloat32Array = value
    fun kotlin_echo_float64(value: PackedFloat64Array): PackedFloat64Array = value
}
