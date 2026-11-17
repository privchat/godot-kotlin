// Matrix 1.15 (P5-345) — the rename-negative for the three SyntaxHighlighter virtuals. With every name renamed
// away, each public entry falls through to the base implementation declared next to the virtuals in
// scene/resources/syntax_highlighter.h: the GDVIRTUAL spellings live at :52-54 and the C++ defaults they fall back to
// answer an empty Dictionary (`_get_line_syntax_highlighting_impl`, :57) or do nothing (`_clear_highlighting_cache`
// :60, `_update_cache` :63). So the counters below stay at zero while the engine-side entries keep running, which is
// what the attach/update cells prove: `set_text_edit` (scene/resources/syntax_highlighter.cpp:89-101) reaches
// `update_cache()` without any script answer, and `get_line_syntax_highlighting` (:37-53) still caches a reply for a
// line it never asked the script about.
// The renamed spellings count and record nothing but their own name, because a method the engine cannot find is inert
// by construction: the return type a script-only name carries would be marshalled for no caller. The answered twin
// `kotlin_custom_highlighter.kt` is what covers the Dictionary marshalling; this file only proves the *name* is the
// thing the engine keys on.
package test.project

import godot.api.SyntaxHighlighter

class KotlinCustomHighlighterUnbound : SyntaxHighlighter() {
    var clearReads = 0L
    var updateReads = 0L
    var lineReads = 0L
    private var askedLines = mutableListOf<String>()
    private var attachSeen = "unset"

    fun _clear_highlighting_cache_unused() {
        clearReads++
        attachSeen = editorId()
    }

    fun _update_cache_unused() {
        updateReads++
        attachSeen = editorId()
    }

    fun _get_line_syntax_highlighting_unused(line: Long) {
        lineReads++
        askedLines.add(line.toString())
        attachSeen = editorId()
    }

    private fun editorId(): String {
        val editor = getTextEdit()
        return if (editor == null) "detached" else editor.instanceId.toString()
    }

    fun kotlin_state(): String = kotlin_highlighter_state()

    fun kotlin_highlighter_state(): String =
        "script=KotlinCustomHighlighterUnbound clear=$clearReads update=$updateReads lines=$lineReads " +
            "asked=${askedLines.joinToString(";")} attached=$attachSeen"
}
