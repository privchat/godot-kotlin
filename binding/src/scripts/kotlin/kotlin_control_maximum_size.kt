package test.project

import godot.api.Control
import godot.scripting.Vector2

class KotlinControlMaximumSize : Control() {
    private var limits = Vector2(48.0, 32.0)

    fun configure(width: Double, height: Double) {
        limits = Vector2(width, height)
    }

    fun _get_maximum_size(): Vector2 = limits
}
