// Matrix 1.15 (P5-345) — the Kotlin side of the GUI callback family. The driver runs the same sequence twice: once
// straight from GDScript on one TextEdit/SyntaxHighlighter, once through these entry points on an identically seeded
// twin, and the two rendered token strings must be equal. That makes the comparison about the binding (does a Kotlin
// call marshal `caret_index`, `select(...)` and the answered Dictionary to the same engine behaviour and the same
// observed state as the script-language reference?) rather than about the script virtuals, which the fixture cells
// cover on their own.
// The objects arrive as instance ids and are re-wrapped per call: a parameter the engine passed to a script is
// borrowed, and keeping its wrapper would leave a reference this side never owned.
// `paste` is deliberately absent from the sequence — see the driver header for the headless clipboard reading.
package test.project

import godot.api.TextEdit
import godot.api.asSyntaxHighlighterOrNull
import godot.api.asTextEditOrNull
import godot.scripting.GodotObject
import godot.scripting.Node2D

class GuiCallbackStore : Node2D() {
    var textRuns = 0L
    var highlightRuns = 0L

    fun textEditChannel(teId: Long): String {
        val te = GodotObject.wrap(teId).asTextEditOrNull() ?: return "missing=1"
        textRuns++
        te.setCaretLine(0, false)
        te.setCaretColumn(0)
        te.backspace(-1)
        te.setCaretColumn(2)
        te.backspace(0)
        te.select(1, 0, 1, 3, 0)
        te.cut(-1)
        te.setCaretLine(0, false)
        te.setCaretColumn(0)
        te.copy(0)
        te.pastePrimaryClipboard(-1)
        return renderTextEdit(te)
    }

    fun highlighterChannel(shId: Long, line: Long): String {
        val sh = GodotObject.wrap(shId).asSyntaxHighlighterOrNull() ?: return "missing=1"
        highlightRuns++
        val first = sh.getLineSyntaxHighlighting(line)
        val again = sh.getLineSyntaxHighlighting(line)
        // Answer-only tokens: which TextEdit a highlighter is attached to names a different object per pair, so the
        // driver asserts that from each fixture's own state instead of from a string the two channels must share.
        return "line=$line size=${first.size} cols=${columns(first)} again=${again.size}"
    }

    private fun renderTextEdit(te: TextEdit): String {
        val selection = if (te.hasSelection(0)) {
            "${te.getSelectionFromLine()}_${te.getSelectionFromColumn()}_" +
                "${te.getSelectionToLine()}_${te.getSelectionToColumn()}"
        } else {
            "none"
        }
        return "text=" + te.getText().replace("\n", "/") + " lines=" + te.getLineCount() +
            " sel=" + selection + " caret=" + te.getCaretLine(0) + "_" + te.getCaretColumn(0) +
            " editable=" + on(te.isEditable()) + " empty_clip=" + on(te.isEmptySelectionClipboardEnabled())
    }

    // Sorted numerically on both channels: the columns are integers, and a lexicographic sort would put "10" before "2".
    private fun columns(answer: Map<Any?, Any?>): String =
        answer.keys.map { it.toString().toLong() }.sorted().joinToString(";")

    private fun on(value: Boolean): String = if (value) "1" else "0"

    fun kotlin_state(): String = "script=GuiCallbackStore text_runs=$textRuns highlight_runs=$highlightRuns"
}
