package test.project

import godot.api.Window
import godot.scripting.Vector2

// Window::get_clamped_minimum_size consumes this override when wrap_controls is enabled.
class KotlinWindowMinimum : Window() {
    private var minimum = Vector2(80.0, 60.0)
    private var asks = 0L
    fun _get_contents_minimum_size(): Vector2 { asks += 1L; return minimum }
    fun kotlin_configure(value: Vector2) { minimum = value }
    fun kotlin_asks(): Long = asks
    fun kotlin_state(): String = "script=KotlinWindowMinimum"
}
