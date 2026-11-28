package godot.scripting

/**
 * Ordered morph targets for a Mesh surface's _surface_get_blend_shape_arrays callback.
 * Pass the vertex count of the same surface returned by _surface_get_arrays.
 * Each supplied normal or tangent channel must also be present in the base surface.
 * Pass the same channels on all targets. Tangents contain four floats per vertex.
 *
 * The binding publishes an empty typed array if a target is malformed or the snapshot
 * exceeds 128 targets or 32768 total target vertices.
 */
class MeshBlendShapeArrays(val vertexCount: Int, shapes: List<Shape>) {
    val shapes: List<Shape> = shapes.toList()

    data class Shape(
        val vertices: PackedVector3Array,
        val normals: PackedVector3Array? = null,
        val tangents: PackedFloat32Array? = null,
    )
}
