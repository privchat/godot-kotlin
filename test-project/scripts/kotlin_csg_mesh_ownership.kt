package test.project

import godot.api.ArrayMesh
import godot.api.CSGShape3D
import godot.scripting.Node
import godot.scripting.ResourcePlacement
import godot.scripting.Transform3D
import godot.scripting.getMeshes

class KotlinCsgMeshOwnership : Node() {
    private val captured = arrayOfNulls<ResourcePlacement<ArrayMesh>>(3)

    fun capture_first(shape: CSGShape3D, child: CSGShape3D): Boolean {
        val first = shape.getMeshes(this).singleOrNull() ?: return false
        val again = shape.getMeshes(this).singleOrNull() ?: return false
        val baked = shape.bakeStaticMesh(this) ?: return false
        captured[0] = first
        captured[1] = again
        val correct = first.resource.instanceId == baked.instanceId && first.resource.instanceId == again.resource.instanceId &&
            first.resource.ownsReference && again.resource.ownsReference &&
            first.transform == identity && again.transform == identity && child.getMeshes(this).isEmpty()
        baked.release()
        return correct
    }

    fun capture_rebuilt(shape: CSGShape3D): Boolean {
        val rebuilt = shape.getMeshes(this).singleOrNull() ?: return false
        captured[2] = rebuilt
        return rebuilt.transform == identity && rebuilt.resource.instanceId != captured[1]?.resource?.instanceId
    }

    fun check_held(firstId: Long, nextId: Long): Boolean {
        val first = captured[0]?.resource ?: return false
        val again = captured[1]?.resource ?: return false
        val next = captured[2]?.resource ?: return false
        return first.instanceId == firstId && again.instanceId == firstId && next.instanceId == nextId &&
            first.getAabb().size.x == 4.0 && next.getAabb().size.x == 6.0
    }

    fun release_slot(slot: Long) {
        captured[slot.toInt()]?.resource?.release()
        captured[slot.toInt()] = null
    }

    fun legacy_refused(shape: CSGShape3D): Boolean =
        runCatching { shape.getMeshes() }.exceptionOrNull()?.message?.contains("with no owner") == true

    private val identity = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
}
