package test.project

import godot.api.Mesh
import godot.api.MeshLibrary
import godot.api.NavigationMesh
import godot.api.Texture2D
import godot.scripting.Node

class KotlinMeshLibraryNullSlots : Node() {
    fun set_assets(library: MeshLibrary, id: Long, mesh: Mesh, navigation: NavigationMesh, preview: Texture2D) {
        library.setItemMesh(id, mesh)
        library.setItemNavigationMesh(id, navigation)
        library.setItemPreview(id, preview)
    }

    fun clear_assets(library: MeshLibrary, id: Long) {
        library.setItemMesh(id, null)
        library.setItemNavigationMesh(id, null)
        library.setItemPreview(id, null)
    }

    fun reject_overwide(library: MeshLibrary, id: Long): Boolean {
        val wrapped = id + (1L shl 32)
        return listOf(
            runCatching { library.setItemMesh(wrapped, null) },
            runCatching { library.setItemNavigationMesh(wrapped, null) },
            runCatching { library.setItemPreview(wrapped, null) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
    }
}
