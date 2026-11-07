package test.project

import godot.api.Control
import godot.scripting.Vector2

class MaxSizeControl : Control() {
    fun _get_maximum_size(): Vector2 = Vector2(80.0, 45.0)

    fun kotlin_state(): String = "script=MaxSizeControl"
}
