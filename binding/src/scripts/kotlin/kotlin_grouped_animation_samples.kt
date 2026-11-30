package test.project

import godot.api.Animation
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.NodePath
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array

class KotlinGroupedAnimationSamples : Resource() {
    @Export var sampleValues: Map<String, List<PackedFloat32Array>> = mapOf()
    @Export var sampleTimes: Map<String, List<PackedFloat64Array>> = mapOf()

    fun echo_values(input: Map<String, List<PackedFloat32Array>>): Map<String, List<PackedFloat32Array>> = input
    fun echo_times(input: Map<String, List<PackedFloat64Array>>): Map<String, List<PackedFloat64Array>> = input

    fun apply_track(animation: Animation, path: NodePath, name: String, row: Int): Boolean {
        val times = sampleTimes[name]?.getOrNull(row)?.values ?: return false
        val values = sampleValues[name]?.getOrNull(row)?.values ?: return false
        if (times.size < 2 || times.size != values.size ||
            times.any { it !in 0.0..animation.length } ||
            (1 until times.size).any { times[it] <= times[it - 1] }
        ) return false
        val track = animation.addTrack(Animation.TrackType.VALUE)
        if (track < 0L) return false
        animation.trackSetPath(track, path)
        for (index in times.indices) {
            if (animation.trackInsertKey(track, times[index], values[index].toDouble()) < 0L) {
                animation.removeTrack(track)
                return false
            }
        }
        return true
    }

    fun invalid_values(): Map<String, List<PackedFloat32Array>> =
        mapOf("invalid" to listOf(PackedFloat32Array(listOf(Float.NaN))))

    fun invalid_times(): Map<String, List<PackedFloat64Array>> =
        mapOf("invalid" to listOf(PackedFloat64Array(listOf(Double.POSITIVE_INFINITY))))
}
