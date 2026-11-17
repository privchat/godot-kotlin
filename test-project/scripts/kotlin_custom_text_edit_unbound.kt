// Matrix 1.15 (P5-345) — the rename-negative for the six TextEdit overridable actions. Every name is renamed away,
// so each public wrapper falls through to its own internal (scene/gui/text_edit.cpp:5194-5234 →
// `_handle_unicode_input_internal` :8505-8536, `_backspace_internal` :8538-8588, `_cut_internal` :8590-8628,
// `_copy_internal` :8630-8668, `_paste_internal` :8670-8717, `_paste_primary_clipboard_internal` :8719-8739) and the
// text the driver seeded is edited by the engine. The counters here therefore stay at zero while the text moves,
// which is the half of the pair that shows the answered fixture is the one refusing the edit.
package test.project

import godot.api.TextEdit

class KotlinCustomTextEditUnbound : TextEdit() {
    var unicodeReads = 0L
    var backspaceReads = 0L
    var cutReads = 0L
    var copyReads = 0L
    var pasteReads = 0L
    var primaryReads = 0L
    private var unicodeChars = mutableListOf<String>()
    private var unicodeCarets = mutableListOf<String>()
    private var backspaceCarets = mutableListOf<String>()
    private var cutCarets = mutableListOf<String>()
    private var copyCarets = mutableListOf<String>()
    private var pasteCarets = mutableListOf<String>()
    private var primaryCarets = mutableListOf<String>()

    fun _handle_unicode_input_unused(unicodeChar: Long, caretIndex: Long) {
        unicodeReads++
        unicodeChars.add(unicodeChar.toString())
        unicodeCarets.add(caretIndex.toString())
    }

    fun _backspace_unused(caretIndex: Long) {
        backspaceReads++
        backspaceCarets.add(caretIndex.toString())
    }

    fun _cut_unused(caretIndex: Long) {
        cutReads++
        cutCarets.add(caretIndex.toString())
    }

    fun _copy_unused(caretIndex: Long) {
        copyReads++
        copyCarets.add(caretIndex.toString())
    }

    fun _paste_unused(caretIndex: Long) {
        pasteReads++
        pasteCarets.add(caretIndex.toString())
    }

    fun _paste_primary_clipboard_unused(caretIndex: Long) {
        primaryReads++
        primaryCarets.add(caretIndex.toString())
    }

    fun kotlin_state(): String = kotlin_text_edit_state()

    fun kotlin_text_edit_state(): String =
        "script=KotlinCustomTextEditUnbound unicode=$unicodeReads uni_chars=${unicodeChars.joinToString(";")} " +
            "uni_carets=${unicodeCarets.joinToString(";")} backspace=$backspaceReads " +
            "bs_carets=${backspaceCarets.joinToString(";")} cut=$cutReads cut_carets=${cutCarets.joinToString(";")} " +
            "copy=$copyReads copy_carets=${copyCarets.joinToString(";")} paste=$pasteReads " +
            "paste_carets=${pasteCarets.joinToString(";")} primary=$primaryReads " +
            "primary_carets=${primaryCarets.joinToString(";")}"
}
