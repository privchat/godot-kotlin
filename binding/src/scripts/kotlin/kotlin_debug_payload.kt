package test.project

import godot.api.EditorDebuggerPlugin
import godot.api.Engine
import godot.api.setMeta
import godot.scripting.EditorDebuggerPayload
import godot.scripting.PackedByteArray
import godot.scripting.PackedInt32Array
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinDebugPayload : EditorDebuggerPlugin() {
    private var saved: List<Any?>? = null

    fun _has_capture(prefix: String): Boolean = prefix == "debugsnap"

    fun _capture(message: String, data: EditorDebuggerPayload, sessionId: Int): Boolean {
        val items = data.values
        return when (message) {
            "debugsnap:sample" -> {
                saved = items
                Engine.setMeta(StringName("debugsnap_valid"), matches(items))
                true
            }
            "debugsnap:check" -> {
                val accepted = items == listOf(99L) && saved?.let(::matches) == true
                val session = getSession(this, sessionId.toLong()) ?: return false
                try {
                    session.sendMessage("debugsnap:ack", listOf(if (accepted) "exact" else "wrong", 99L))
                } finally {
                    session.release()
                }
                Engine.setMeta(StringName("debugsnap_retained"), accepted)
                true
            }
            else -> {
                Engine.setMeta(StringName("debugsnap_unexpected"), true)
                false
            }
        }
    }

    private fun matches(items: List<Any?>): Boolean {
        val map = items.getOrNull(1) as? Map<*, *> ?: return false
        val nested = map["nested"] as? List<*> ?: return false
        val bytes = nested.getOrNull(0) as? PackedByteArray ?: return false
        val ints = nested.getOrNull(1) as? PackedInt32Array ?: return false
        return items.size == 2 && items[0] == 9007199254740993L &&
            map.size == 2 && map.containsKey("nil") && map["nil"] == null &&
            nested.size == 3 && bytes.values == listOf(0.toUByte(), 255.toUByte()) &&
            ints.values == listOf(Int.MIN_VALUE, Int.MAX_VALUE) && nested[2] == "雪"
    }
}
