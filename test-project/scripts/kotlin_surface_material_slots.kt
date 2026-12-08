package test.project

import godot.api.ImporterMesh
import godot.api.Material
import godot.api.Mesh
import godot.api.MeshInstance3D
import godot.scripting.Node

class KotlinSurfaceMaterialSlots : Node() {
    fun set_base(mesh: Mesh, index: Long, material: Material?) =
        mesh.surfaceSetMaterial(index, material)

    fun set_override(mesh: MeshInstance3D, index: Long, material: Material?) =
        mesh.setSurfaceOverrideMaterial(index, material)

    fun set_importer(mesh: ImporterMesh, index: Long, material: Material?) =
        mesh.setSurfaceMaterial(index, material)

    fun reject_overwide(mesh: Mesh, instance: MeshInstance3D, importer: ImporterMesh, index: Long): Boolean {
        val wrapped = index + (1L shl 32)
        return listOf(
            runCatching { set_base(mesh, wrapped, null) },
            runCatching { set_override(instance, wrapped, null) },
            runCatching { set_importer(importer, wrapped, null) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
    }
}
