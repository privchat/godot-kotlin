package test.project

import godot.api.ArrayMesh
import godot.api.Mesh
import godot.api.Shape3D
import godot.api.asGridMap
import godot.api.asMeshLibrary
import godot.scripting.Basis
import godot.scripting.GodotObject
import godot.scripting.GodotScript
import godot.scripting.ResourcePlacement
import godot.scripting.Transform3D
import godot.scripting.Vector3
import godot.scripting.getBakeMeshes
import godot.scripting.getItemShapes
import godot.scripting.getMeshes

class GridMapResourceRowsStore : GodotScript() {
    fun kotlin_state(): String = "script=GridMapResourceRowsStore"

    private val identity = Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    private var sources: List<ResourcePlacement<Mesh>> = emptyList()
    private var baked: List<ResourcePlacement<ArrayMesh>> = emptyList()
    private var shapes: List<ResourcePlacement<Shape3D>> = emptyList()

    fun verify_empty(gridId: Long, libraryId: Long): Boolean {
        val grid = GodotObject.wrap(gridId).asGridMap()
        val library = GodotObject.wrap(libraryId).asMeshLibrary()
        return grid.getMeshes(this).isEmpty() && grid.getBakeMeshes(this).isEmpty() &&
            library.getItemShapes(this, 11L).isEmpty()
    }

    fun capture_placements(gridId: Long, libraryId: Long): List<Long> {
        val grid = GodotObject.wrap(gridId).asGridMap()
        val library = GodotObject.wrap(libraryId).asMeshLibrary()
        check(refusesBorrow { grid.getMeshes() })
        check(refusesBorrow { grid.getBakeMeshes() })
        check(refusesBorrow { library.getItemShapes(11L) })
        check(runCatching { grid.getMeshes(GodotScript()) }.exceptionOrNull()?.message?.contains("Reference owner") == true)
        sources = grid.getMeshes(this)
        baked = grid.getBakeMeshes(this)
        shapes = library.getItemShapes(this, 11L)
        check(sources.size == 2 && baked.size == 1 && shapes.size == 1)
        check(sources.map { it.transform.origin.x }.sorted() == listOf(0.25, 2.25))
        check(sources.all {
            it.transform.basis == identity && it.transform.origin.y == 0.5 && it.transform.origin.z == 0.75
        })
        check(baked.single().transform == Transform3D(identity, Vector3(0.0, 0.0, 0.0)))
        check(baked.single().resource.getSurfaceCount() > 0L)
        check(shapes.single().transform == Transform3D(identity, Vector3(0.125, 0.25, 0.5)))
        check(sources[0].resource.instanceId == sources[1].resource.instanceId)
        return listOf(sources[0].resource.instanceId, baked.single().resource.instanceId, shapes.single().resource.instanceId)
    }

    fun release_first_mesh(): Boolean {
        val mesh = sources.first().resource
        mesh.release()
        return !mesh.release()
    }

    fun release_baked_mesh(): Boolean {
        val mesh = baked.single().resource
        mesh.release()
        return !mesh.release()
    }

    private fun refusesBorrow(operation: () -> Unit): Boolean =
        runCatching(operation).exceptionOrNull()?.message?.contains("RefCounted inside a Variant") == true
}
