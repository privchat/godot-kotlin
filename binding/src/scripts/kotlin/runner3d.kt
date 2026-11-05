// P2-16 — the 3D game path: a Kotlin script on a CharacterBody3D falls under gravity from its own physics step,
// passes an Area3D (body_entered reaches a Kotlin closure) and lands on a StaticBody3D floor. A GodotScript-based
// script attaches to any object; the owner is read back as a CharacterBody3D, and anything else simply idles.
package test.project

import godot.api.asCharacterBody3DOrNull
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Vector3

class Runner3D : GodotScript() {
    var frames = 0L
    var entered = ""

    fun kotlin_watch(area: Node): Long = Godot.connectArgs(area, "body_entered", this) { args ->
        entered += args.node(0).name + ";"
    }

    fun _physics_process(delta: Double) {
        val body = Godot.objectOf(instanceId).asCharacterBody3DOrNull() ?: return
        frames += 1L
        val v = body.velocity
        body.velocity = if (body.isOnFloor()) Vector3(0.0, 0.0, 0.0) else Vector3(0.0, v.y - 9.8 * delta, 0.0)
        body.moveAndSlide()
    }

    fun kotlin_state(): String {
        val body = Godot.objectOf(instanceId).asCharacterBody3DOrNull()
        return "script=Runner3D frames=$frames floor=${body?.isOnFloor()} y=${body?.position?.y} entered=$entered"
    }
}
