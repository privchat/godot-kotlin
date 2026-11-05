// P3-2a — a script whose engine base is CharacterBody2D itself (C#: `partial class Hero : CharacterBody2D`), so the
// wrapper's own members are the script's members: `velocity` and `moveAndSlide()` are called on `this`.
package test.project

import godot.api.CharacterBody2D
import godot.scripting.Export
import godot.scripting.Vector2

class HeroBody : CharacterBody2D() {
    @Export var speed: Double = 120.0

    var steps = 0L
    var readied = 0L

    override fun _ready() {
        readied += 1L
    }

    override fun _physics_process(delta: Double) {
        velocity = Vector2(speed, 0.0)
        moveAndSlide()
        steps += 1L
    }

    fun kotlin_velocity_x(): Double = velocity.x

    fun kotlin_state(): String = "script=HeroBody ready=$readied steps=$steps speed=$speed"
}
