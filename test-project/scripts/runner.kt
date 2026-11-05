// P2-11 — a game-path acceptance, not a type tour: a Kotlin script drives a CharacterBody2D from its own physics
// step, runs through an Area2D whose `body_entered` reaches a Kotlin closure, and is stopped by a StaticBody2D wall.
// `scene/game_probe.gd` builds the level, lets real physics frames run, and reads the outcome back.
package test.project

import godot.api.asCharacterBody2DOrNull
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.Vector2

class Runner : Node2D() {
    @Export var speed: Double = 240.0

    var frames = 0L
    var collisions = 0L
    var entered = ""

    /** Connects the trigger's `body_entered` to a closure that records which body went in. */
    fun kotlin_watch(area: Node): Long = Godot.connectArgs(area, "body_entered", this) { args ->
        entered += args.node(0).name + ";"
    }

    override fun _physics_process(delta: Double) {
        // The script mounts on any Node2D (its declared base); only a CharacterBody2D owner moves. Asking the strict
        // downcast every frame on another owner would throw from the physics step 60 times a second.
        val body = asCharacterBody2DOrNull() ?: return
        frames += 1L
        body.velocity = Vector2(speed, 0.0)
        body.moveAndSlide()
        collisions += body.getSlideCollisionCount()
    }

    fun kotlin_state(): String =
        "script=Runner frames=$frames x=${position.x} wall=${asCharacterBody2DOrNull()?.isOnWall()} " +
            "collisions_seen=${collisions > 0} entered=$entered"
}
