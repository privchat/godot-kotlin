// Matrix 1.15 (P5-344) — the rename-negative for the five Mesh virtuals `kotlin_custom_mesh.kt` newly drives. The
// protocol virtuals `mesh_lods_probe.kt` already answers (`_get_surface_count`, `_surface_get_arrays`,
// `_surface_get_format`, `_surface_get_primitive_type`, `_surface_get_lods`, `_surface_get_blend_shape_arrays`,
// `_get_blend_shape_count`, `_surface_get_material`) stay under their real names so the engine runs exactly the same
// public calls; only `_get_aabb`, `_surface_get_array_len`, `_surface_get_array_index_len`, `_get_blend_shape_name`
// and `_surface_set_material` are renamed away. With nothing to call, `Mesh::get_aabb` answers the AABB it constructed
// (scene/resources/mesh.cpp:284-288),
// `generate_triangle_mesh` computes faces_size 0 and returns the never-instantiated member (:300/:316-318/:404), so
// `get_faces` (:524-530) and `create_trimesh_shape` (:580-600) answer empty, `get_blend_shape_name` answers an empty
// StringName (:274-278) so `MeshInstance3D::find_blend_shape_by_name` returns -1
// (scene/3d/mesh_instance_3d.cpp:159-169), and `surface_get_material` answers null after a set
// (mesh.cpp:258-266/:262-266).
package test.project

import godot.api.Material
import godot.api.Mesh
import godot.scripting.AABB
import godot.scripting.MeshLods
import godot.scripting.PackedArray
import godot.scripting.StringName
import godot.scripting.Vector3

class KotlinCustomMeshUnbound : Mesh() {
    var aabbReads = 0L
    var lenReads = 0L
    var indexLenReads = 0L
    var nameReads = 0L
    var materialSets = 0L

    fun _get_surface_count(): Long = 1L

    fun _surface_get_format(index: Long): Long =
        if (index == 0L) (Mesh.ArrayFormat.FORMAT_VERTEX or Mesh.ArrayFormat.FORMAT_INDEX).value else 0L

    fun _surface_get_primitive_type(index: Long): Long =
        if (index == 0L) Mesh.PrimitiveType.TRIANGLES.value else 0L

    fun _surface_get_arrays(index: Long): Any? {
        val arrays = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        if (index == 0L) {
            arrays[Mesh.ArrayType.VERTEX.value.toInt()] =
                PackedArray.vector3(listOf(Vector3(0.0, 0.0, 0.0), Vector3(1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0)))
            arrays[Mesh.ArrayType.INDEX.value.toInt()] = PackedArray.int32(listOf(0L, 1L, 2L))
        }
        return arrays
    }

    fun _surface_get_blend_shape_arrays(index: Long): Any? = emptyList<Any?>()

    fun _surface_get_lods(index: Long): Any? = MeshLods(mapOf(2.5 to listOf(0L, 1L, 2L)))

    /** Kept live on purpose: with one name to compare, `find_blend_shape_by_name` still enumerates and asks. */
    fun _get_blend_shape_count(): Long = 1L

    fun _surface_get_material(index: Long): Material? = null

    fun _get_aabb_unused(): AABB {
        aabbReads++
        return AABB(Vector3(-1.0, -2.0, -3.0), Vector3(2.0, 4.0, 6.0))
    }

    fun _surface_get_array_len_unused(index: Long): Long {
        lenReads++
        return 3L
    }

    fun _surface_get_array_index_len_unused(index: Long): Long {
        indexLenReads++
        return 3L
    }

    fun _get_blend_shape_name_unused(index: Long): StringName {
        nameReads++
        return StringName("breath")
    }

    fun _surface_set_material_unused(index: Long, material: Material?) {
        materialSets++
    }

    fun kotlin_state(): String = kotlin_mesh_state()

    fun kotlin_mesh_state(): String =
        "script=KotlinCustomMeshUnbound aabb=$aabbReads len=$lenReads index_len=$indexLenReads names=$nameReads " +
            "sets=$materialSets"
}
