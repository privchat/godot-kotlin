// Matrix 1.15 (P5-344) — the custom-Mesh protocol no probe had answered: `_get_aabb`, `_surface_get_array_len`,
// `_surface_get_array_index_len`, `_surface_set_material`, `_get_blend_shape_name`. Each is reached by a caller of the
// engine's own, never by a call this binding makes:
//  * `Mesh::get_aabb` (scene/resources/mesh.cpp:284-288, fallback an empty AABB) and `MeshInstance3D::get_aabb`
//    (scene/3d/mesh_instance_3d.cpp:239-241) forward straight to it.
//  * `Mesh::generate_triangle_mesh` (mesh.cpp:290-408) asks `_surface_get_primitive_type` (:298/:330),
//    `_surface_get_format` (:300/:302/:337/:352), `_surface_get_array_index_len` (:300/:306/:334/:353),
//    `_surface_get_array_len` (:300/:334/:345) and `_surface_get_arrays` (:342), then caches the result in
//    `triangle_mesh` (:404-407) — so those counters move once per object, and `Mesh::get_faces` (mesh.cpp:524-530) and
//    `Mesh::create_trimesh_shape` (mesh.cpp:580-600, an empty Ref when there are no faces) are two public consumers.
//  * `Mesh::surface_set_material` (mesh.cpp:258-260) forwards the index to `_surface_set_material` with no range
//    check at all, so refusing an index this mesh does not have is the fixture's own policy and the probe checks that
//    a refused write cannot disturb the accepted one.
//  * `MeshInstance3D::find_blend_shape_by_name` (mesh_instance_3d.cpp:159-169) enumerates
//    `Mesh::get_blend_shape_count`/`get_blend_shape_name` (mesh.cpp:268-278, fallback 0 / empty StringName), and
//    `ImporterMesh::from_mesh` (scene/resources/3d/importer_mesh.cpp:919-941) is a second caller of the name, the
//    format, the primitive type, the arrays, the lod dictionary and the blend-shape arrays.
// `_set_blend_shape_name` is refused by name, not silently skipped: the pinned dump binds the virtual on Mesh
// (godot-api/4.8-beta3/extension_api.json, class Mesh → `_set_blend_shape_name`) but binds no `set_blend_shape_name`
// wrapper, and each concrete subclass overrides the C++ setter instead — see the evidence log.
package test.project

import godot.api.Material
import godot.api.Mesh
import godot.scripting.AABB
import godot.scripting.MeshLods
import godot.scripting.PackedArray
import godot.scripting.StringName
import godot.scripting.Vector3

/** One indexed triangle, its index list deliberately longer than the vertex list so both lengths are asked for. */
class KotlinCustomMesh : Mesh() {
    val vertices = listOf(Vector3(0.0, 0.0, 0.0), Vector3(2.0, 0.0, 0.0), Vector3(0.0, 3.0, 0.0))
    val indices = listOf(0L, 1L, 2L, 2L, 1L, 0L)
    private val shapeNames = mutableListOf(StringName("breath"))
    private var stored: Material? = null

    var surfaceCountReads = 0L
    var aabbReads = 0L
    var lenReads = 0L
    var indexLenReads = 0L
    var formatReads = 0L
    var typeReads = 0L
    var arraysReads = 0L
    var lodReads = 0L
    var blendShapeArraysReads = 0L
    var blendCountReads = 0L
    var nameReads = 0L
    var materialSets = 0L
    var refusedSets = 0L
    var materialReads = 0L
    var lastMaterialId = -1L

    fun _get_surface_count(): Long {
        surfaceCountReads++
        return 1L
    }

    /** Asked by `MeshInstance3D::get_aabb` and by `Mesh::get_aabb` itself; never cached by the engine. */
    fun _get_aabb(): AABB {
        aabbReads++
        return AABB(Vector3(-1.0, -2.0, -3.0), Vector3(2.0, 4.0, 6.0))
    }

    /** The vertex count. `generate_triangle_mesh` asks this even for an indexed surface (mesh.cpp:345). */
    fun _surface_get_array_len(index: Long): Long {
        lenReads++
        return if (index == 0L) vertices.size.toLong() else 0L
    }

    /** The index count, which is why the rebuilt face list has six entries for three vertices. */
    fun _surface_get_array_index_len(index: Long): Long {
        indexLenReads++
        return if (index == 0L) indices.size.toLong() else 0L
    }

    /** `FORMAT_VERTEX | FORMAT_INDEX`; the engine reads the INDEX bit to pick `_surface_get_array_index_len`. */
    fun _surface_get_format(index: Long): Long {
        formatReads++
        return if (index == 0L) (Mesh.ArrayFormat.FORMAT_VERTEX or Mesh.ArrayFormat.FORMAT_INDEX).value else 0L
    }

    fun _surface_get_primitive_type(index: Long): Long {
        typeReads++
        return if (index == 0L) Mesh.PrimitiveType.TRIANGLES.value else 0L
    }

    fun _surface_get_arrays(index: Long): Any? {
        arraysReads++
        val arrays = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        if (index == 0L) {
            arrays[Mesh.ArrayType.VERTEX.value.toInt()] = PackedArray.vector3(vertices)
            arrays[Mesh.ArrayType.INDEX.value.toInt()] = PackedArray.int32(indices)
        }
        return arrays
    }

    fun _surface_get_blend_shape_arrays(index: Long): Any? {
        blendShapeArraysReads++
        if (index != 0L) return emptyList<Any?>()
        val arrays = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        arrays[Mesh.ArrayType.VERTEX.value.toInt()] = PackedArray.vector3(vertices)
        return listOf(arrays)
    }

    fun _surface_get_lods(index: Long): Any? {
        lodReads++
        return MeshLods(mapOf(2.5 to listOf(0L, 1L, 2L)))
    }

    fun _get_blend_shape_count(): Long {
        blendCountReads++
        return shapeNames.size.toLong()
    }

    /** Reached by `MeshInstance3D.find_blend_shape_by_name` and by `ImporterMesh.from_mesh`. */
    fun _get_blend_shape_name(index: Long): StringName {
        nameReads++
        return if (index >= 0L && index < shapeNames.size.toLong()) shapeNames[index.toInt()] else StringName("")
    }

    fun _surface_set_material(index: Long, material: Material?) {
        if (index != 0L) {
            refusedSets++
            return
        }
        materialSets++
        stored = material
        lastMaterialId = material?.instanceId ?: -1L
    }

    fun _surface_get_material(index: Long): Material? {
        materialReads++
        return if (index == 0L) stored else null
    }

    /** The fixture's own tables, so the probe derives the expected face order instead of restating it. */
    fun kotlin_mesh_tables(): String =
        "vertices=" + vertices.joinToString(",") { "${it.x.toInt()}_${it.y.toInt()}_${it.z.toInt()}" } +
            " indices=" + indices.joinToString(",")

    fun kotlin_state(): String = kotlin_mesh_state()

    fun kotlin_mesh_state(): String =
        "script=KotlinCustomMesh surfaces=$surfaceCountReads aabb=$aabbReads len=$lenReads index_len=$indexLenReads " +
            "format=$formatReads type=$typeReads arrays=$arraysReads lods=$lodReads bs_arrays=$blendShapeArraysReads " +
            "blend_count=$blendCountReads names=$nameReads sets=$materialSets refused_sets=$refusedSets " +
            "reads=$materialReads stored=$lastMaterialId"
}
