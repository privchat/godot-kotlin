package test.project

import godot.api.Resource
import godot.api.ShapeCast2D
import godot.api.ShapeCast3D
import godot.scripting.ShapeCastSnapshot
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.collisionSnapshot
import godot.scripting.refreshCollisionSnapshot

class KotlinShapeCastSnapshots : Resource() {
    private var hit2: ShapeCastSnapshot<Vector2>? = null
    private var hit3: ShapeCastSnapshot<Vector3>? = null

    fun scan2(id: Long, refresh: Boolean): Boolean {
        val cast = ShapeCast2D.wrap(id)
        val captured = (if (refresh) cast.refreshCollisionSnapshot(this) else cast.collisionSnapshot()) ?: return false
        hit2 = captured
        return true
    }

    fun scan3(id: Long, refresh: Boolean): Boolean {
        val cast = ShapeCast3D.wrap(id)
        val captured = (if (refresh) cast.refreshCollisionSnapshot(this) else cast.collisionSnapshot()) ?: return false
        hit3 = captured
        return true
    }

    fun measure(dimensions: Long): List<Long> {
        val snapshot = if (dimensions == 2L) hit2 else hit3
        return snapshot?.contacts?.flatMap { contact ->
            val hit = contact.collider
            listOf(hit.colliderId, hit.colliderRid.id, hit.shapeIndex, if (hit.isColliderAlive()) 1L else 0L)
        }.orEmpty()
    }

    fun motion(dimensions: Long): Vector2 {
        val snapshot = if (dimensions == 2L) hit2 else hit3
        return snapshot?.let { Vector2(it.safeFraction, it.unsafeFraction) } ?: Vector2(-1.0, -1.0)
    }

    fun match2(id: Long): Boolean = matches(hit2, ShapeCast2D.wrap(id).getCollisionResult())
    fun match3(id: Long): Boolean = matches(hit3, ShapeCast3D.wrap(id).getCollisionResult())

    private fun <V> matches(snapshot: ShapeCastSnapshot<V>?, raw: List<Any?>): Boolean {
        val contacts = snapshot?.contacts ?: return false
        return contacts.size == raw.size && contacts.zip(raw).all { (contact, row) ->
            val record = row as? Map<*, *> ?: return@all false
            contact.point == record["point"] && contact.normal == record["normal"] &&
                contact.linearVelocity == record["linear_velocity"] && contact.collider.colliderRid == record["rid"] &&
                contact.collider.colliderId == record["collider_id"] && contact.collider.shapeIndex == record["shape"]
        }
    }
}
