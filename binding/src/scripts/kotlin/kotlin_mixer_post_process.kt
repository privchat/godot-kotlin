package test.project

import godot.api.Animation
import godot.api.AnimationPlayer
import godot.scripting.Vector2

/** Values returned here are consumed by AnimationMixer before it applies value tracks to the target. */
class KotlinMixerPostProcess : AnimationPlayer() {
    private var calls = 0L
    private var validArguments = true
    private var targetId = 0L
    private var enabled = true

    fun kotlin_configure(target: Long, transform: Boolean) {
        targetId = target
        enabled = transform
    }

    fun _post_process_key_value(animation: Animation, track: Long, value: Any?, objectId: Long, objectSubIdx: Long): Any? {
        calls++
        validArguments = validArguments && animation.resourceName == "PostProcessClip" &&
            animation.getTrackCount() == 2L && track in 0L..1L && objectId == targetId && objectSubIdx == -1L
        if (!enabled) return value
        return when (value) {
            is Double -> value * 2.0 + 1.0
            is Vector2 -> Vector2(value.x + 10.0, value.y - 5.0)
            else -> value
        }
    }

    fun kotlin_state(): String = "script=KotlinMixerPostProcess calls=$calls valid=$validArguments"
}
