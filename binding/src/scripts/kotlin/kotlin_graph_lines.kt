package test.project

import godot.api.GraphEdit
import godot.scripting.PackedVector2Array
import godot.scripting.Vector2

class KotlinGraphLines : GraphEdit() {
    fun kotlin_state(): String = "script=KotlinGraphLines"

    fun _get_connection_line(fromPosition: Vector2, toPosition: Vector2): PackedVector2Array =
        PackedVector2Array(listOf(fromPosition, Vector2(fromPosition.x, toPosition.y), toPosition))

    fun kotlin_echo_line(line: PackedVector2Array): PackedVector2Array = line
}
