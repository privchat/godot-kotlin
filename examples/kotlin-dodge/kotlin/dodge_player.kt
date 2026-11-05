// The player: moved by the four input actions, kept inside the arena, and hurt by enemies — a flash animation, a
// sound, and the `damaged` signal the game root listens to.
package dodge

import godot.api.CharacterBody2D
import godot.api.Input
import godot.api.asAnimationPlayer
import godot.api.asAudioStreamPlayer
import godot.scripting.Export
import godot.scripting.Signal
import godot.scripting.StringName
import godot.scripting.Vector2

class DodgePlayer : CharacterBody2D() {
    @Export var speed: Double = 260.0

    var lives = 3L
    var hits = 0L

    @Signal fun damaged(livesLeft: Long) {}

    override fun _physics_process(delta: Double) {
        val direction = Input.getVector(StringName("move_left"), StringName("move_right"),
            StringName("move_up"), StringName("move_down"))
        velocity = Vector2(direction.x * speed, direction.y * speed)
        moveAndSlide()
        position = Vector2(position.x.coerceIn(20.0, 620.0), position.y.coerceIn(20.0, 460.0))
    }

    /** Called by an enemy that touched this body. */
    fun hit() {
        if (lives <= 0L) return
        lives -= 1L
        hits += 1L
        getNode("Flash").asAnimationPlayer().play(StringName("hit"))
        getNode("HitSound").asAudioStreamPlayer().play()
        emitSignal(::damaged, lives)
    }

    fun kotlin_lives(): Long = lives

    fun kotlin_state(): String = "script=DodgePlayer lives=$lives hits=$hits x=${position.x} y=${position.y}"
}
