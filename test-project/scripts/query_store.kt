// P5-26 — matrix 1.5/1.6: the generated API now answers `Dictionary`/`Array` results (read through the Variant path)
// and carries 2D physics queries and sprite animation. A ray is cast from Kotlin through `get_world_2d()` →
// `direct_space_state.intersect_ray(query)`; the answer is a Kotlin map whose `collider` is the hit node, `position` a
// Vector2 and `rid` an RID. An AnimatedSprite2D is played from Kotlin and its SpriteFrames read back.
package test.project

import godot.api.AnimatedSprite2D
import godot.api.asCanvasItem
import godot.api.asPhysicsRayQueryParameters2D
import godot.api.asStaticBody2DOrNull
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node2D
import godot.scripting.RID
import godot.scripting.StringName
import godot.scripting.Vector2

class QueryStore : Node2D() {
    fun kotlin_ray(fromX: Double, toX: Double, y: Double): String {
        val world = GodotObject.wrap(instanceId).asCanvasItem().getWorld2d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val held = Godot.instantiateRef("PhysicsRayQueryParameters2D", this)
        val query = held.asPhysicsRayQueryParameters2D()
        query.from = Vector2(fromX, y)
        query.to = Vector2(toX, y)
        val hit = space.intersectRay(query)
        held.release()
        world.release()
        if (hit.isEmpty()) return "miss"
        val collider = (hit["collider"] as? GodotObject)?.asStaticBody2DOrNull()?.name ?: "?"
        val position = hit["position"] as? Vector2
        val rid = hit["rid"] as? RID
        val keys = hit.keys.map { key -> key.toString() }.sorted().joinToString(",")
        val hasRid = rid != null && rid.id != 0L
        return "hit=$collider x=${position?.x?.toLong()} rid=$hasRid keys=$keys"
    }

    fun kotlin_play(sprite: AnimatedSprite2D): String {
        sprite.play(StringName("run"))
        val frames = sprite.getSpriteFrames(this)
        val count = frames?.getFrameCount(StringName("run")) ?: -1L
        frames?.release()
        return "playing=${sprite.isPlaying()} animation=${sprite.animation.text} frames=$count"
    }

    fun kotlin_frame(sprite: AnimatedSprite2D): Long = sprite.frame

    fun kotlin_state(): String = "script=QueryStore"
}
