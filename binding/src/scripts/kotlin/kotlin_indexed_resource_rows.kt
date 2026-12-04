package test.project

import godot.api.Mesh
import godot.api.MeshLibrary
import godot.api.Resource
import godot.scripting.Export

class KotlinIndexedResourceRows : Resource() {
    @Export var alternatives: Map<Long, List<Mesh?>> = mapOf()
    @Export var requiredMeshes: Map<Long, List<Mesh>> = mapOf()

    @Export var inspectorMeshes: Map<Int, List<Mesh?>> = mapOf()
    @Export var inspectorRequired: Map<Int, List<Mesh>> = mapOf()

    fun echo_inspector(value: Map<Int, List<Mesh?>>): Map<Int, List<Mesh?>> = value

    fun echo_alternatives(value: Map<Long, List<Mesh?>>): Map<Long, List<Mesh?>> = value

    fun replace_alternatives(value: Map<Long, List<Mesh?>>) {
        alternatives = value
    }

    fun echo_required(value: Map<Long, List<Mesh>>): Map<Long, List<Mesh>> = value

    fun apply_variant(library: MeshLibrary, id: Long, slot: Long): Boolean {
        if (id !in 0L..Int.MAX_VALUE.toLong() || slot !in 0L..Int.MAX_VALUE.toLong()) return false
        val selected = alternatives[id]?.getOrNull(slot.toInt()) ?: return false
        if (id !in library.getItemList()) return false
        library.setItemMesh(id, selected)
        return true
    }
}
