package godot.scripting

/**
 * Mesh LOD distances and their packed index arrays for a Godot Variant return.
 * The snapshot holds values only and can be kept after the engine callback returns.
 */
class MeshLods(levels: Map<Double, List<Long>>) {
    internal val entries = levels.mapValues { (distance, indices) ->
        require(distance.isFinite() && distance > 0.0) { "A mesh LOD distance must be finite and positive" }
        require(indices.all { it in 0..Int.MAX_VALUE.toLong() }) { "A mesh LOD index must fit in a signed 32-bit integer" }
        PackedArray.int32(indices)
    }
}
