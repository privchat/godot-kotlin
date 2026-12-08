package test.project

import godot.api.Control
import godot.scripting.Vector2

class KotlinCursorWidth : Control() {
    private var cursor = 0L

    fun kotlin_reply(value: Long) {
        cursor = value
    }

    fun _get_cursor_shape(atPosition: Vector2): Long =
        if (atPosition.x == 5.0 && atPosition.y == 7.0) cursor else 16L
}
