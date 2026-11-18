package test.project

import godot.api.Container
import godot.scripting.PackedInt32Array
import godot.scripting.Tool

@Tool
class KotlinContainerFlags : Container() {
    private var alternate = false
    private var horizontalAsks = 0L
    private var verticalAsks = 0L

    fun _get_allowed_size_flags_horizontal(): PackedInt32Array {
        horizontalAsks += 1
        return PackedInt32Array(if (alternate) listOf(8, 2) else listOf(4, 1, 4, 123))
    }

    fun _get_allowed_size_flags_vertical(): PackedInt32Array {
        verticalAsks += 1
        return PackedInt32Array(if (alternate) listOf(16, 1) else emptyList())
    }

    fun kotlin_configure() { alternate = true }
    fun kotlin_horizontal_asks(): Long = horizontalAsks
    fun kotlin_vertical_asks(): Long = verticalAsks
    fun kotlin_state(): String = "script=KotlinContainerFlags"
}
