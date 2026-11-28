package test.project

import godot.api.PhysicsBody2D
import godot.api.PhysicsBody3D
import godot.api.PhysicsTestMotionParameters2D
import godot.api.PhysicsTestMotionParameters3D
import godot.api.PhysicsTestMotionResult2D
import godot.api.PhysicsTestMotionResult3D
import godot.api.Resource
import godot.scripting.PackedArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedInt64Array
import godot.scripting.PhysicsBodyMotionSnapshot
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.testMotionSnapshot

class KotlinPhysicsBodyMotionSnapshots : Resource() {
    private var first2D: PhysicsBodyMotionSnapshot<Vector2>? = null

    fun query_2d(body: PhysicsBody2D, parameters: PhysicsTestMotionParameters2D,
        result: PhysicsTestMotionResult2D, remember: Boolean): Any? {
        val snapshot = body.testMotionSnapshot(parameters, result) ?: return null
        if (remember) first2D = snapshot
        return PackedArray.float64(data2D(snapshot))
    }

    fun old_data_2d(): PackedFloat64Array = PackedFloat64Array(first2D?.let(::data2D) ?: emptyList())
    fun old_ids_2d(): PackedInt64Array = PackedInt64Array(first2D?.contacts.orEmpty().flatMap {
        listOf(it.collider.colliderId, it.collider.colliderRid.id, it.collider.shapeIndex, it.localShapeIndex)
    })

    private fun data2D(snapshot: PhysicsBodyMotionSnapshot<Vector2>): List<Double> =
        coordinates(snapshot.travel) + coordinates(snapshot.remainder) +
            listOf(snapshot.safeFraction ?: -1.0, snapshot.unsafeFraction ?: -1.0) +
            snapshot.contacts.flatMap {
                coordinates(it.point) + coordinates(it.normal) + coordinates(it.colliderVelocity) + listOf(it.depth)
            }

    private fun coordinates(value: Vector2): List<Double> = listOf(value.x, value.y)

    private var first3D: PhysicsBodyMotionSnapshot<Vector3>? = null

    fun query_3d(body: PhysicsBody3D, parameters: PhysicsTestMotionParameters3D,
        result: PhysicsTestMotionResult3D, remember: Boolean): Any? {
        val snapshot = body.testMotionSnapshot(parameters, result) ?: return null
        if (remember) first3D = snapshot
        return PackedArray.float64(data3D(snapshot))
    }

    fun old_data_3d(): PackedFloat64Array = PackedFloat64Array(first3D?.let(::data3D) ?: emptyList())
    fun old_ids_3d(): PackedInt64Array = PackedInt64Array(first3D?.contacts.orEmpty().flatMap {
        listOf(it.collider.colliderId, it.collider.colliderRid.id, it.collider.shapeIndex, it.localShapeIndex)
    })

    private fun data3D(snapshot: PhysicsBodyMotionSnapshot<Vector3>): List<Double> =
        coordinates(snapshot.travel) + coordinates(snapshot.remainder) +
            listOf(snapshot.safeFraction ?: -1.0, snapshot.unsafeFraction ?: -1.0) +
            snapshot.contacts.flatMap {
                coordinates(it.point) + coordinates(it.normal) + coordinates(it.colliderVelocity) + listOf(it.depth)
            }

    private fun coordinates(value: Vector3): List<Double> = listOf(value.x, value.y, value.z)

    fun live_count(): Long = (first2D?.contacts.orEmpty() + first3D?.contacts.orEmpty())
        .count { it.collider.isColliderAlive() }.toLong()
}
