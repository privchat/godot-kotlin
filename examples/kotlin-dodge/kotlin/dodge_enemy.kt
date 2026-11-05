// An enemy: falls at the settings' speed and hurts the player on contact, then disappears.
package dodge

import godot.api.Area2D
import godot.binding.asDodgePlayer
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Vector2

class DodgeEnemy : Area2D() {
    @Export var speed: Double = 160.0

    override fun _ready() {
        Godot.connectArgs(this, "body_entered", this) { args ->
            val body = args.node(0)
            val player = body.asDodgePlayer()
            if (player != null) {
                player.hit()
                queueFree()
            }
        }
    }

    override fun _physics_process(delta: Double) {
        position = Vector2(position.x, position.y + speed * delta)
        if (position.y > 520.0) queueFree()
    }

    fun kotlin_state(): String = "script=DodgeEnemy y=${position.y}"
}
