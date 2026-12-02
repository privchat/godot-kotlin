package godot.scripting

import godot.api.CodeEdit
import godot.api.EditorInterface
import godot.api.Engine
import godot.api.Script
import godot.api.Thread
import godot.api.asCodeEditOrNull
import godot.binding.EngineCall

/** A single CodeEdit selection, with zero-based Godot line and column coordinates. */
data class ScriptCodeSelection internal constructor(
    val text: String,
    val fromLine: Long,
    val fromColumn: Long,
    val toLine: Long,
    val toColumn: Long,
    internal val editorId: Long,
    internal val version: Long,
)

/** The script tab used by the Script Editor's modern code context menu. */
class ScriptCodeMenuContext internal constructor(val filePath: String, private val editorId: Long) {
    /** A borrowed CodeEdit when this script is still active in the editor. */
    val editor: CodeEdit?
        get() {
            if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
            val scripts = EditorInterface.getScriptEditor() ?: return null
            val edit = scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull()
                ?.takeIf { it.instanceId == editorId } ?: return null
            val current = EngineCall.objectIdOrNull(scripts.instanceId, "ScriptEditor", "get_current_script", 2146468882L, 0)
                ?: return null
            return edit.takeIf { Script.wrap(current).resourcePath == filePath }
        }

    /** Capture the selection only while there is exactly one caret and it selects text. */
    fun selection(): ScriptCodeSelection? = editor?.let(::readSelection)

    /** Replace the same selection in one native undo operation. A stale or read-only buffer is left untouched. */
    fun replaceSelection(expected: ScriptCodeSelection, replacement: String): Boolean {
        if ('\u0000' in replacement) return false
        val edit = editor ?: return false
        if (!edit.isEditable() || readSelection(edit) != expected) return false
        if (replacement != expected.text) edit.insertTextAtCaret(replacement, 0L)
        return true
    }

    private fun readSelection(edit: CodeEdit): ScriptCodeSelection? {
        if (edit.getCaretCount() != 1L || !edit.hasSelection(0L)) return null
        return ScriptCodeSelection(edit.getSelectedText(0L), edit.getSelectionFromLine(0L), edit.getSelectionFromColumn(0L),
            edit.getSelectionToLine(0L), edit.getSelectionToColumn(0L), edit.instanceId, edit.getVersion())
    }
}
