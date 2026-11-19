package godot.scripting

/**
 * Triangle geometry for `PrimitiveMesh._create_mesh_array`.
 *
 * Vertices and optional normals and UVs use Godot's packed array formats.
 * Indices address the vertex array; omitting them draws consecutive triples.
 */
class PrimitiveMeshArrays(
    val vertices: PackedVector3Array,
    val normals: PackedVector3Array? = null,
    val uvs: PackedVector2Array? = null,
    val indices: PackedInt32Array? = null,
)
