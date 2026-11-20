package godot.scripting

/**
 * Triangle geometry for `PrimitiveMesh._create_mesh_array`.
 *
 * Optional channels use one entry per vertex, with four floats per tangent.
 * Indices address the vertex array; omitting them draws consecutive triples.
 */
class PrimitiveMeshArrays(
    val vertices: PackedVector3Array,
    val normals: PackedVector3Array? = null,
    val uvs: PackedVector2Array? = null,
    val indices: PackedInt32Array? = null,
    val tangents: PackedFloat32Array? = null,
    val colors: PackedColorArray? = null,
    val secondaryUvs: PackedVector2Array? = null,
)
