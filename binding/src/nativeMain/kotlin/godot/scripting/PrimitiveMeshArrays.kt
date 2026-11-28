package godot.scripting

/**
 * Geometry for `PrimitiveMesh._create_mesh_array`.
 *
 * Optional channels use one entry per vertex, with four floats per tangent.
 * Indices address the vertex array. Triangle meshes draw in triples. A PointMesh
 * draws each vertex or index as a point.
 * Supply [skin] to emit the two optional skinning channels together.
 * Custom channels use the engine's default RGBA8_UNORM format. Each supplied
 * channel takes four unsigned bytes per vertex. Omitted channels remain empty.
 */
class PrimitiveMeshArrays(
    val vertices: PackedVector3Array,
    val normals: PackedVector3Array? = null,
    val uvs: PackedVector2Array? = null,
    val indices: PackedInt32Array? = null,
    val tangents: PackedFloat32Array? = null,
    val colors: PackedColorArray? = null,
    val secondaryUvs: PackedVector2Array? = null,
    val skin: PrimitiveMeshSkin? = null,
    val custom0: PackedByteArray? = null,
    val custom1: PackedByteArray? = null,
    val custom2: PackedByteArray? = null,
    val custom3: PackedByteArray? = null,
)

/**
 * Four or eight consecutive bone indices and weights per vertex in mesh vertex order.
 *
 * Both arrays must have the same length. Indices must fit the renderer's unsigned
 * 16-bit storage. Weights must be finite and in 0..1. Authors choose how to
 * distribute weights among the slots, including zero weights for unused slots.
 */
class PrimitiveMeshSkin(
    val bones: PackedInt32Array,
    val weights: PackedFloat32Array,
)
