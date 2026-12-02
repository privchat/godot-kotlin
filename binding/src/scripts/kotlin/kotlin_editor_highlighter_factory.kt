package test.project

import godot.api.EditorSyntaxHighlighter
import godot.api.Engine
import godot.api.ResourceLoader
import godot.api.asScript
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.Color
import godot.scripting.EditorHighlighterFactoryResult
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.SyntaxHighlighting
import godot.scripting.Tool
import godot.scripting.createTabHighlighter

@Tool
class KotlinEditorHighlighterFactory : EditorSyntaxHighlighter() {
    private val calls = StringName("r146_factory_calls")
    private val mode = StringName("r146_factory_mode")
    private val serial = StringName("r146_factory_serial")

    fun _get_name(): String = "Parity tab colors"
    fun _get_supported_languages(): PackedStringArray = PackedStringArray(listOf("GDScript"))

    fun _create(): EditorHighlighterFactoryResult? {
        val next = ((Engine.getMeta(calls, 0L) as? Long) ?: 0L) + 1
        Engine.setMeta(calls, next)
        val scenario = Engine.getMeta(mode, "") as? String
        val script = if (scenario == "wrong") ResourceLoader.load(this, "res://wrong-factory-type.gd")
            else getRef("script", this)
        if (script == null) return null
        try {
            val result = createTabHighlighter(script.asScript()) { instance ->
                instance.setMeta(serial, next)
                if (scenario == "decline") Engine.setMeta(StringName("r146_refused_id"), instance.instanceId)
                scenario != "decline"
            }
            if (scenario == "wrong") Engine.setMeta(StringName("r146_wrong_rejected"), result == null)
            return result
        } finally {
            script.release()
        }
    }

    fun _get_line_syntax_highlighting(line: Long): SyntaxHighlighting {
        val id = getMeta(serial, 0L) as? Long ?: 0L
        val editor = getTextEdit() ?: return SyntaxHighlighting(emptyMap())
        if (!editor.getLine(line).startsWith("# factory")) return SyntaxHighlighting(emptyMap())
        val color = if (id % 2L == 1L) Color(1.0, 0.0, 0.0) else Color(0.0, 1.0, 0.0)
        return SyntaxHighlighting(mapOf(0 to color))
    }
}
