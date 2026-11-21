package test.project

import godot.api.GraphEdit
import godot.scripting.GodotObject
import godot.scripting.PackedVector2Array
import godot.scripting.StringName
import godot.scripting.Vector2

class KotlinGraphLines : GraphEdit() {
    fun kotlin_state(): String = "script=KotlinGraphLines"

    fun _get_connection_line(fromPosition: Vector2, toPosition: Vector2): PackedVector2Array =
        PackedVector2Array(listOf(fromPosition, Vector2(fromPosition.x, toPosition.y), toPosition))

    fun kotlin_echo_line(line: PackedVector2Array): PackedVector2Array = line

    private var start = Vector2(0.0, 0.0)
    private var finish = Vector2(0.0, 0.0)
    private var sourceId = 0L
    private var targetId = 0L
    private var input = false
    private var output = false
    private var acknowledged = false
    private var denied = false
    private var allow = false

    fun kotlin_set_port_anchors(from: Vector2, to: Vector2, source: Long, target: Long) {
        start = from
        finish = to
        sourceId = source
        targetId = target
    }

    fun kotlin_set_hover_allowed(enabled: Boolean) {
        allow = enabled
    }

    fun kotlin_port_state(): String =
        "input=$input output=$output accepted=$acknowledged rejected=$denied"

    private fun nearPort(node: GodotObject?, port: Long, position: Vector2, expectedId: Long, anchor: Vector2): Boolean =
        port == 0L && expectedId != 0L && node?.instanceId == expectedId &&
            kotlin.math.abs(position.x - anchor.x) < 4 && kotlin.math.abs(position.y - anchor.y) < 4

    fun _is_in_input_hotzone(node: GodotObject?, port: Long, position: Vector2): Boolean {
        val hit = nearPort(node, port, position, targetId, finish)
        if (hit) input = true
        return hit
    }

    fun _is_in_output_hotzone(node: GodotObject?, port: Long, position: Vector2): Boolean {
        val hit = nearPort(node, port, position, sourceId, start)
        if (hit) output = true
        return hit
    }

    fun _is_node_hover_valid(from: StringName, fromPort: Long, to: StringName, toPort: Long): Boolean {
        if (from.text != "Source" || to.text != "Target" || fromPort != 0L || toPort != 0L) return false
        if (allow) acknowledged = true else denied = true
        return allow
    }
}
