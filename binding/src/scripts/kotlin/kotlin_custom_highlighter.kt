// Matrix 1.15 (P5-345) — the three SyntaxHighlighter virtuals no game-mode probe had answered (the editor fixture
// `KotlinSyntaxHighlighter` answers `_get_line_syntax_highlighting` on an `@Tool` EditorSyntaxHighlighter).
// All three live in scene/resources/syntax_highlighter.cpp and each has a second, script-only caller worth knowing
// about before reading the cells below:
//  * `_get_line_syntax_highlighting(line)` — asked by the public `get_line_syntax_highlighting` (:37-53). That entry
//    caches, so the virtual runs only for a line that is not cached yet, and it never runs at all while the
//    highlighter is detached: `text_edit == nullptr` returns an empty Dictionary *before* the virtual call and before
//    the cache write (:43-45). The base implementation (`_get_line_syntax_highlighting_impl`, header:57) answers an
//    empty Dictionary.
//  * `_clear_highlighting_cache` — asked by the public `clear_highlighting_cache` (:68-75), which clears the engine
//    cache before asking, and by `update_cache`.
//  * `_update_cache` — asked by the public `update_cache` (:77-87), which clears the cache, returns early while
//    detached, and only then calls the virtual. The engine also calls it from the unbound `set_text_edit` (:89-101),
//    which is what `TextEdit.set_syntax_highlighter` runs: it connects `lines_edited_from` and ends with
//    `update_cache()`, so attaching alone produces one clear plus one update.
// `_lines_edited_from` (:55-66) erases every cached row from the edited line minus one up to the highest cached key,
// which is the invalidation cell: after `set_line` the same line number must be re-asked.
// The answer is built from the line's own text, so the expected dictionary is derived by the driver, not restated.
package test.project

import godot.api.SyntaxHighlighter
import godot.scripting.Color
import godot.scripting.SyntaxHighlighting

class KotlinCustomHighlighter : SyntaxHighlighter() {
    var clearReads = 0L
    var updateReads = 0L
    var lineReads = 0L
    private var askedLines = mutableListOf<String>()
    private var attachSeen = "unset"

    fun _clear_highlighting_cache() {
        clearReads++
        attachSeen = editorId()
    }

    fun _update_cache() {
        updateReads++
        attachSeen = editorId()
    }

    fun _get_line_syntax_highlighting(line: Long): SyntaxHighlighting {
        lineReads++
        askedLines.add(line.toString())
        attachSeen = editorId()
        val editor = getTextEdit()
        val text = if (editor == null) "" else editor.getLine(line)
        val column = text.indexOf('#')
        val colors = mutableMapOf<Int, Color>()
        if (column >= 0) {
            colors[column] = Color(1.0, 0.0, 0.0)
            colors[text.length] = Color(0.0, 1.0, 0.0)
        }
        return SyntaxHighlighting(colors)
    }

    private fun editorId(): String {
        val editor = getTextEdit()
        return if (editor == null) "detached" else editor.instanceId.toString()
    }

    fun kotlin_state(): String = kotlin_highlighter_state()

    fun kotlin_highlighter_state(): String =
        "script=KotlinCustomHighlighter clear=$clearReads update=$updateReads lines=$lineReads " +
            "asked=${askedLines.joinToString(";")} attached=$attachSeen"
}
