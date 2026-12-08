package test.project

import godot.api.MeshLibrary
import godot.api.Shape3D
import godot.scripting.Node
import godot.scripting.RefCounted
import godot.scripting.ResourcePlacement
import godot.scripting.Transform3D
import godot.scripting.Vector3
import godot.scripting.getItemShapes
import godot.scripting.replaceItemShapePlacements

class KotlinGridMapShapeWrite : Node() {
    fun put_two(library: MeshLibrary, id: Long, first: Shape3D, firstTransform: Transform3D,
        second: Shape3D, secondTransform: Transform3D): Boolean =
        library.replaceItemShapePlacements(id, listOf(ResourcePlacement(first, firstTransform), ResourcePlacement(second, secondTransform)))

    fun put_one(library: MeshLibrary, id: Long, shape: Shape3D, transform: Transform3D): Boolean =
        library.replaceItemShapePlacements(id, listOf(ResourcePlacement(shape, transform)))

    fun clear_item(library: MeshLibrary, id: Long): Boolean =
        library.replaceItemShapePlacements(id, emptyList())

    fun reject_invalid(library: MeshLibrary, id: Long, first: Shape3D, transform: Transform3D, illegal: RefCounted): Boolean {
        val good = ResourcePlacement(first, transform)
        val forged = ResourcePlacement(Shape3D.wrap(illegal.instanceId), transform)
        val badTransform = good.copy(transform = Transform3D(transform.basis, Vector3(Double.NaN, 0.0, 0.0)))
        val owned = library.getItemShapes(this, id)
        val released = owned.first()
        owned.forEach { it.resource.release() }
        return !library.replaceItemShapePlacements(id, listOf(good, forged)) &&
            !library.replaceItemShapePlacements(id, listOf(good, badTransform)) &&
            !library.replaceItemShapePlacements(id, listOf(good, released)) &&
            !library.replaceItemShapePlacements(id + (1L shl 32), emptyList()) &&
            !library.replaceItemShapePlacements(id + 100, listOf(good)) &&
            !library.replaceItemShapePlacements(id, List(4097) { good })
    }
}
