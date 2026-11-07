package test.project

import godot.api.EditorSyntaxHighlighter
import godot.scripting.Color
import godot.scripting.SyntaxHighlighting
import godot.scripting.Tool

@Tool
class KotlinSyntaxHighlighter : EditorSyntaxHighlighter() {
    fun _get_name(): String = "Kotlin Probe Colors"

    fun _get_line_syntax_highlighting(line: Long): SyntaxHighlighting {
        val editor = requireNotNull(getTextEdit())
        val text = editor.getLine(line)
        PipelineLog.note("highlight:line:$line:$text")
        return when {
            text.endsWith("# invalid") -> SyntaxHighlighting(mapOf(-1 to Color(1.0, 0.0, 0.0)))
            text.endsWith("# green") -> SyntaxHighlighting(mapOf(0 to Color(0.0, 1.0, 0.0)))
            text.endsWith("# orange") -> SyntaxHighlighting(mapOf(
                4 to Color(0.0, 0.0, 1.0),
                0 to Color(1.0, 0.5, 0.0),
            ))
            else -> SyntaxHighlighting(emptyMap())
        }
    }

    fun kotlin_state(): String = "script=KotlinSyntaxHighlighter"
}
