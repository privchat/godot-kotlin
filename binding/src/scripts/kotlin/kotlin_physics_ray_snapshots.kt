package test.project

import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsIntersectRayResult2D
import godot.api.PhysicsIntersectRayResult3D
import godot.api.PhysicsRayQueryParameters2D
import godot.api.PhysicsRayQueryParameters3D
import godot.api.Resource
import godot.scripting.PackedArray
import godot.scripting.PackedInt64Array
import godot.scripting.PhysicsRayHit2D
import godot.scripting.PhysicsRayHit3D
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.intersectRaySnapshot

class KotlinPhysicsRaySnapshots : Resource() {
    private var first2D: PhysicsRayHit2D? = null
    private var first3D: PhysicsRayHit3D? = null

    fun ray_2d(
        space: PhysicsDirectSpaceState2D, parameters: PhysicsRayQueryParameters2D,
        result: PhysicsIntersectRayResult2D, remember: Boolean,
    ): Any? {
        val hit = space.intersectRaySnapshot(parameters, result) ?: return null
        if (remember) first2D = hit
        return PackedArray.int64(listOf(hit.collider.colliderId, hit.collider.colliderRid.id, hit.collider.shapeIndex))
    }

    fun ray_3d(
        space: PhysicsDirectSpaceState3D, parameters: PhysicsRayQueryParameters3D,
        result: PhysicsIntersectRayResult3D, remember: Boolean,
    ): Any? {
        val hit = space.intersectRaySnapshot(parameters, result) ?: return null
        if (remember) first3D = hit
        return PackedArray.int64(listOf(hit.collider.colliderId, hit.collider.colliderRid.id, hit.collider.shapeIndex, hit.faceIndex))
    }

    fun old_2d(): PackedInt64Array = first2D?.let {
        PackedInt64Array(listOf(it.collider.colliderId, it.collider.colliderRid.id, it.collider.shapeIndex))
    } ?: PackedInt64Array(emptyList())

    fun old_3d(): PackedInt64Array = first3D?.let {
        PackedInt64Array(listOf(it.collider.colliderId, it.collider.colliderRid.id, it.collider.shapeIndex, it.faceIndex))
    } ?: PackedInt64Array(emptyList())

    fun position_2d(): Vector2 = first2D?.position ?: Vector2(0.0, 0.0)
    fun normal_2d(): Vector2 = first2D?.normal ?: Vector2(0.0, 0.0)
    fun position_3d(): Vector3 = first3D?.position ?: Vector3(0.0, 0.0, 0.0)
    fun normal_3d(): Vector3 = first3D?.normal ?: Vector3(0.0, 0.0, 0.0)

    fun live_count(): Long {
        val firstAlive = if (first2D?.collider?.isColliderAlive() == true) 1L else 0L
        val secondAlive = if (first3D?.collider?.isColliderAlive() == true) 1L else 0L
        return firstAlive + secondAlive
    }
}
