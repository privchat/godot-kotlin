package test.project

import godot.api.Animation
import godot.api.Gradient
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.insertMethodTrackKey
import godot.scripting.replaceMethodTrackKey

class KotlinAnimationMethodKeys : Node() {
    fun insert_key(animation: Animation, track: Long, data: Gradient): Boolean =
        animation.insertMethodTrackKey(track, 0.25, StringName("initial_key"),
            listOf(data, 9_007_199_254_740_993L, StringName("first"), metadata()), 0.75) == 0L

    fun replace_key(animation: Animation, track: Long, data: Gradient): Boolean =
        animation.replaceMethodTrackKey(track, 0, StringName("replacement_key"),
            listOf(data, 9_007_199_254_740_995L, StringName("second"), metadata()))

    private fun metadata(): List<Any?> =
        listOf(null, mapOf("offset" to Vector2(3.0, 4.0), "name" to StringName("payload")))

    fun clear_key(animation: Animation, track: Long) = animation.trackRemoveKey(track, 0)

    fun reject_invalid(animation: Animation, track: Long, unrelated: Long, data: Gradient): Boolean {
        val valid = StringName("replacement_key")
        val stale = data.retainFor(this)
        stale.release()
        return !animation.replaceMethodTrackKey(track, 0, StringName(""), emptyList()) &&
            !animation.replaceMethodTrackKey(track, 0, valid, listOf(data, Any())) &&
            !animation.replaceMethodTrackKey(track, 0, valid, listOf(mapOf("stale" to stale))) &&
            !animation.replaceMethodTrackKey(track, 0, valid, List(65) { 1L }) &&
            !animation.replaceMethodTrackKey(track, 0, valid, listOf(List(1025) { 1L })) &&
            !animation.replaceMethodTrackKey(track, 1L shl 32, valid, listOf(data)) &&
            !animation.replaceMethodTrackKey(unrelated, 0, valid, listOf(data)) &&
            animation.insertMethodTrackKey(track, Double.NaN, valid, listOf(data)) == null
    }
}
