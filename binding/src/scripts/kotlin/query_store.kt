// P5-26 — matrix 1.5/1.6: the generated API now answers `Dictionary`/`Array` results (read through the Variant path)
// and carries 2D physics queries and sprite animation. A ray is cast from Kotlin through `get_world_2d()` →
// `direct_space_state.intersect_ray(query)`; the answer is a Kotlin map whose `collider` is the hit node, `position` a
// Vector2 and `rid` an RID. An AnimatedSprite2D is played from Kotlin and its SpriteFrames read back.
package test.project

import godot.api.AnimatedSprite2D
import godot.api.AnimationTree
import godot.api.asAnimationNodeStateMachinePlayback
import godot.api.getIndexed
import godot.api.setIndexed
import godot.api.Node3D
import godot.api.asCircleShape2D
import godot.api.asPhysicsPointQueryParameters2D
import godot.api.asPhysicsPointQueryParameters3D
import godot.api.asPhysicsRayQueryParameters3D
import godot.api.asPhysicsShapeQueryParameters3D
import godot.api.asSphereShape3D
import godot.api.asPhysicsShapeQueryParameters2D
import godot.api.asStaticBody3DOrNull
import godot.api.asCanvasItem
import godot.api.asPhysicsRayQueryParameters2D
import godot.api.asStaticBody2DOrNull
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node2D
import godot.scripting.NodePath
import godot.scripting.RID
import godot.scripting.StringName
import godot.scripting.Basis
import godot.scripting.Transform2D
import godot.scripting.Transform3D
import godot.scripting.Vector2
import godot.scripting.Vector3
import kotlin.math.roundToLong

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

    /** Matrix 1.6 — the colliders whose shapes contain the point, by name, sorted. */
    fun kotlin_point(x: Double, y: Double): String {
        val world = GodotObject.wrap(instanceId).asCanvasItem().getWorld2d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val held = Godot.instantiateRef("PhysicsPointQueryParameters2D", this)
        val query = held.asPhysicsPointQueryParameters2D()
        query.position = Vector2(x, y)
        val hits = space.intersectPoint(query)
        held.release()
        world.release()
        return colliderNames(hits)
    }

    /**
     * Matrix 1.6 — a circle of [radius] at ([x], [y]) moved by ([dx], 0): what it overlaps where it starts, how far it
     * can travel before touching (`cast_motion`'s safe/unsafe fractions), and the rest-info keys at the start.
     */
    fun kotlin_shape(x: Double, y: Double, radius: Double, dx: Double): String {
        val world = GodotObject.wrap(instanceId).asCanvasItem().getWorld2d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val circleRef = Godot.instantiateRef("CircleShape2D", this)
        circleRef.asCircleShape2D().radius = radius
        val held = Godot.instantiateRef("PhysicsShapeQueryParameters2D", this)
        val query = held.asPhysicsShapeQueryParameters2D()
        query.setShape(circleRef.asCircleShape2D())
        query.transform = Transform2D(1.0, 0.0, 0.0, 1.0, x, y)
        query.motion = Vector2(dx, 0.0)
        val overlaps = colliderNames(space.intersectShape(query))
        val fractions = space.castMotion(query)
        val rest = space.getRestInfo(query).keys.map { it.toString() }.sorted().joinToString(",")
        held.release()
        circleRef.release()
        world.release()
        val safe = fractions.getOrNull(0)?.let { (it * 100).toLong() } ?: -1L
        return "overlaps=$overlaps safe=$safe% rest=$rest"
    }

    /** Matrix 1.6 — a 3D ray from [anchor]'s world: the collider's name and the hit's x, or "miss". */
    fun kotlin_ray3d(anchor: Node3D, fromX: Double, toX: Double, y: Double): String {
        val world = anchor.getWorld3d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val held = Godot.instantiateRef("PhysicsRayQueryParameters3D", this)
        val query = held.asPhysicsRayQueryParameters3D()
        query.from = Vector3(fromX, y, 0.0)
        query.to = Vector3(toX, y, 0.0)
        val hit = space.intersectRay(query)
        held.release()
        world.release()
        if (hit.isEmpty()) return "miss"
        val collider = (hit["collider"] as? GodotObject)?.asStaticBody3DOrNull()?.name ?: "?"
        val position = hit["position"] as? Vector3
        return "hit=$collider x=${position?.x?.roundToLong()}"
    }

    /** Matrix 1.6 — a 3D point query: the colliders containing ([x], 0, 0), by name. */
    fun kotlin_point3d(anchor: Node3D, x: Double): String {
        val world = anchor.getWorld3d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val held = Godot.instantiateRef("PhysicsPointQueryParameters3D", this)
        held.asPhysicsPointQueryParameters3D().position = Vector3(x, 0.0, 0.0)
        val hits = space.intersectPoint(held.asPhysicsPointQueryParameters3D())
        held.release()
        world.release()
        return colliderNames3d(hits)
    }

    /** Matrix 1.6 — a sphere of [radius] at ([x], 0, 0) moving +[dx] on x: what it overlaps and its safe fraction. */
    fun kotlin_shape3d(anchor: Node3D, x: Double, radius: Double, dx: Double): String {
        val world = anchor.getWorld3d(this) ?: return "no-world"
        val space = world.directSpaceState ?: return "no-space"
        val sphereRef = Godot.instantiateRef("SphereShape3D", this)
        sphereRef.asSphereShape3D().radius = radius
        val held = Godot.instantiateRef("PhysicsShapeQueryParameters3D", this)
        val query = held.asPhysicsShapeQueryParameters3D()
        query.setShape(sphereRef.asSphereShape3D())
        query.transform = Transform3D(Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0), Vector3(x, 0.0, 0.0))
        query.motion = Vector3(dx, 0.0, 0.0)
        val overlaps = colliderNames3d(space.intersectShape(query))
        val safe = space.castMotion(query).getOrNull(0)?.let { (it * 100).toLong() } ?: -1L
        held.release()
        sphereRef.release()
        world.release()
        return "overlaps=$overlaps safe=$safe%"
    }

    private fun colliderNames3d(hits: List<Any?>): String =
        hits.mapNotNull { (it as? Map<*, *>)?.get("collider") as? GodotObject }
            .map { it.asStaticBody3DOrNull()?.name ?: it.className }
            .sorted().joinToString("+").ifEmpty { "none" }

    private fun colliderNames(hits: List<Any?>): String =
        hits.mapNotNull { (it as? Map<*, *>)?.get("collider") as? GodotObject }
            .map { it.asNode2DOrNull()?.name ?: it.className }
            .sorted().joinToString("+").ifEmpty { "none" }

    fun kotlin_play(sprite: AnimatedSprite2D): String {
        sprite.play(StringName("run"))
        val frames = sprite.getSpriteFrames(this)
        val count = frames?.getFrameCount(StringName("run")) ?: -1L
        frames?.release()
        return "playing=${sprite.isPlaying()} animation=${sprite.animation.text} frames=$count"
    }

    fun kotlin_frame(sprite: AnimatedSprite2D): Long = sprite.frame

    // Matrix 1.5 — an AnimationTree's state machine driven from Kotlin: its playback is the tree's
    // `parameters/playback` value; `travel` walks the transitions, `start` teleports, and the current state reads back.
    private inline fun <R> withPlayback(tree: AnimationTree, use: (godot.api.AnimationNodeStateMachinePlayback) -> R): R? {
        val held = tree.getRef("parameters/playback", this) ?: return null
        try {
            return use(held.asAnimationNodeStateMachinePlayback())
        } finally {
            held.release()
        }
    }

    fun kotlin_anim_state(tree: AnimationTree): String =
        withPlayback(tree) { "current=${it.getCurrentNode().text} playing=${it.isPlaying()}" } ?: "no-playback"

    fun kotlin_anim_travel(tree: AnimationTree, to: String): String = withPlayback(tree) { playback ->
        playback.travel(StringName(to))
        "path=" + playback.getTravelPath().joinToString(">") { (it as? StringName)?.text ?: it.toString() }
    } ?: "no-playback"

    /** Matrix 1.5 — a tree parameter (a BlendTree node's amount, a BlendSpace position) written and read from Kotlin. */
    fun kotlin_anim_param(tree: AnimationTree, path: String, value: Double): String {
        tree.setIndexed(NodePath(path), value)
        return "set=${tree.getIndexed(NodePath(path))}"
    }

    fun kotlin_anim_start(tree: AnimationTree, at: String): String = withPlayback(tree) {
        it.start(StringName(at))
        "started"
    } ?: "no-playback"

    fun kotlin_state(): String = "script=QueryStore"
}
