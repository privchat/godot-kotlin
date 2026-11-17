// Matrix 1.15 (P5-346b) — the second channel of the CodeEdit completion family. The driver runs the sequence below
// twice, once straight from GDScript on one plain CodeEdit and once through these entry points on an identically
// seeded twin, and the two rendered strings must be equal; that makes the comparison about the binding (does a Kotlin
// `update_code_completion_options` reach the same engine filtering, the same `code_completion_options`, the same
// selection and the same insertion as the script-language reference?) rather than about the script virtuals, which
// kotlin_custom_code_edit.kt covers on its own.
// The candidate rows are seeded by the driver, through GDScript, into both twins: cross-channel rendering has to stay
// inside what both languages print the same way. An engine value printed through a *language* formatter is not that —
// `str(Color(0.5, 0.5, 0.5, 1))` and `Color(0.5, 0.5, 0.5, 1.0).toString()` are different strings for the same
// Variant — so the seven-key round trip is asserted from each fixture's own state on the answered side, and this
// channel renders sizes, display text, indices and the widget.
// The objects arrive as instance ids and are re-wrapped per call: a parameter the engine passed to a script is
// borrowed, and keeping its wrapper would leave a reference this side never owned.
package test.project

import godot.api.CodeEdit
import godot.api.asCodeEditOrNull
import godot.scripting.GodotObject
import godot.scripting.Node2D

class CodeCompletionStore : Node2D() {
    var runs = 0L

    fun codeEditChannel(ceId: Long): String {
        val ce = GodotObject.wrap(ceId).asCodeEditOrNull() ?: return "missing=1"
        runs++
        // The request is the first step of the sequence, not an extra: on a twin that answers nothing it is what makes
        // the engine emit `code_completion_requested` (scene/gui/code_edit.cpp:2509-2511), and the driver counts that
        // emission per twin, so both channels have to make it.
        ce.requestCodeCompletion(true)
        ce.setCaretLine(0, false)
        // The caret goes at the end of the line the driver seeded, which is what makes the engine's internal filter
        // branch compute a `code_completion_base` (scene/gui/code_edit.cpp:3988-3993) instead of cancelling at :4005-4007.
        ce.setCaretColumn(ce.getLine(0).length.toLong())
        ce.updateCodeCompletionOptions(true)
        val options = ce.getCodeCompletionOptions()
        val order = options.joinToString(",") { (it["display_text"] ?: "-").toString() }
        // `set_code_completion_selected_index` ends in ERR_FAIL_INDEX (scene/gui/code_edit.cpp:2591), so the index the
        // channel picks has to exist on both twins — it does, because both were seeded from the same rows.
        val wanted = if (options.size > 1) 1L else 0L
        ce.setCodeCompletionSelectedIndex(wanted)
        val selected = ce.getCodeCompletionSelectedIndex()
        ce.confirmCodeCompletion(true)
        return render(ce, options.size.toLong(), order, selected)
    }

    private fun render(ce: CodeEdit, size: Long, order: String, selected: Long): String =
        "size=" + size + " order=" + order + " sel=" + selected +
            " text=" + ce.getText().replace("\n", "/") + " lines=" + ce.getLineCount() +
            " caret=" + ce.getCaretLine(0) + "_" + ce.getCaretColumn(0) +
            " editable=" + on(ce.isEditable())

    private fun on(value: Boolean): String = if (value) "1" else "0"

    fun kotlin_state(): String = "script=CodeCompletionStore runs=" + runs
}
