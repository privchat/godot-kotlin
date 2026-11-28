package test.project

import godot.api.PhysicsCastMotionResult2D
import godot.api.PhysicsCastMotionResult3D
import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsShapeQueryParameters2D
import godot.api.PhysicsShapeQueryParameters3D
import godot.api.Resource
import godot.scripting.PhysicsMotionSnapshot
import godot.scripting.PackedArray
import godot.scripting.PackedFloat64Array
import godot.scripting.castMotionSnapshot

class KotlinPhysicsMotionSnapshots : Resource() {
    private var first2D: PhysicsMotionSnapshot? = null
    private var first3D: PhysicsMotionSnapshot? = null

    fun motion_2d(
        space: PhysicsDirectSpaceState2D, parameters: PhysicsShapeQueryParameters2D,
        result: PhysicsCastMotionResult2D, remember: Boolean,
    ): Any? {
        val snapshot = space.castMotionSnapshot(parameters, result) ?: return null
        if (remember) first2D = snapshot
        return PackedArray.float64(components(snapshot))
    }

    fun motion_3d(
        space: PhysicsDirectSpaceState3D, parameters: PhysicsShapeQueryParameters3D,
        result: PhysicsCastMotionResult3D, remember: Boolean,
    ): Any? {
        val snapshot = space.castMotionSnapshot(parameters, result) ?: return null
        if (remember) first3D = snapshot
        return PackedArray.float64(components(snapshot))
    }

    fun old_2d(): PackedFloat64Array = PackedFloat64Array(first2D?.let(::components).orEmpty())
    fun old_3d(): PackedFloat64Array = PackedFloat64Array(first3D?.let(::components).orEmpty())

    private fun components(hit: PhysicsMotionSnapshot): List<Double> =
        listOf(hit.safeFraction, hit.unsafeFraction, if (hit.blocked) 1.0 else 0.0)
}
