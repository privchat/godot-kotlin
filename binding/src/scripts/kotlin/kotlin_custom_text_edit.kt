// Matrix 1.15 (P5-345) — the six TextEdit "overridable actions" no probe had answered. Each one is a
// virtual-first public entry: the wrapper asks the script first and only runs its own internal when nothing answers
// (scene/gui/text_edit.cpp:5194-5234, bound at :7948-7953 with `caret_index` defaulting to -1), so answering here is
// what keeps the engine from editing the text at all:
//  * `_handle_unicode_input(unicode_char, caret_index)` — reached only through a real key, because
//    `TextEdit::handle_unicode_input` has no script binding at all. Two engine callers exist: `gui_input`
//    (scene/gui/text_edit.cpp:2471, the unicode branch at :3322-3327, taken when no ctrl/alt/meta is down — the local
//    `allow_unicode_handling` of :3063 is not a property) and `unhandled_key_input` (:2277, the call at :2287, taken
//    after the GUI stage left the event unhandled, i.e. with a modifier down). Both then `accept_event()`.
//  * `_backspace`/`_cut`/`_copy`/`_paste`/`_paste_primary_clipboard` — one public entry each (`backspace`, `cut`,
//    `copy`, `paste`, `paste_primary_clipboard`), each forwarding the caret index it was handed.
// The counters and the caret lists recorded here are what the driver holds against the sequence it drove, so the
// marshalled `caret_index` is the engine's own value and not one this file restates.
package test.project

import godot.api.TextEdit

class KotlinCustomTextEdit : TextEdit() {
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

    fun _handle_unicode_input(unicodeChar: Long, caretIndex: Long) {
        unicodeReads++
        unicodeChars.add(unicodeChar.toString())
        unicodeCarets.add(caretIndex.toString())
    }

    fun _backspace(caretIndex: Long) {
        backspaceReads++
        backspaceCarets.add(caretIndex.toString())
    }

    fun _cut(caretIndex: Long) {
        cutReads++
        cutCarets.add(caretIndex.toString())
    }

    fun _copy(caretIndex: Long) {
        copyReads++
        copyCarets.add(caretIndex.toString())
    }

    fun _paste(caretIndex: Long) {
        pasteReads++
        pasteCarets.add(caretIndex.toString())
    }

    fun _paste_primary_clipboard(caretIndex: Long) {
        primaryReads++
        primaryCarets.add(caretIndex.toString())
    }

    fun kotlin_state(): String = kotlin_text_edit_state()

    fun kotlin_text_edit_state(): String =
        "script=KotlinCustomTextEdit unicode=$unicodeReads uni_chars=${unicodeChars.joinToString(";")} " +
            "uni_carets=${unicodeCarets.joinToString(";")} backspace=$backspaceReads " +
            "bs_carets=${backspaceCarets.joinToString(";")} cut=$cutReads cut_carets=${cutCarets.joinToString(";")} " +
            "copy=$copyReads copy_carets=${copyCarets.joinToString(";")} paste=$pasteReads " +
            "paste_carets=${pasteCarets.joinToString(";")} primary=$primaryReads " +
            "primary_carets=${primaryCarets.joinToString(";")}"
}
