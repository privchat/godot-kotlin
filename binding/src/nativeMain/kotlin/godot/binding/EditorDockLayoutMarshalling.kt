@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.api.ConfigFile
import godot.scripting.EditorDockLayoutDraft
import godot.scripting.EditorDockLayoutSnapshot
import godot.scripting.EditorWorkspaceState

private const val STATE_KEY = "workspace_state"

internal fun readDockLayout(configId: Long, section: String): EditorDockLayoutSnapshot? {
    if (!ConfigFile.wrap(configId).hasSectionKey(section, STATE_KEY)) return EditorDockLayoutSnapshot(null)
    var state: EditorWorkspaceState? = null
    NodeAccess.callGenerated(configId, "ConfigFile", "get_value", 89809366L, 3,
        listOf(SArg.Text(section), SArg.Text(STATE_KEY), SArg.Nil),
        consumeRaw = { state = readEditorWorkspaceState(it) })
    return state?.let(::EditorDockLayoutSnapshot)
}

internal fun writeDockLayout(draft: EditorDockLayoutDraft, state: EditorWorkspaceState) {
    val encoded = editorWorkspaceDictionary(state.values)
    NodeAccess.callGenerated(draft.configId, "ConfigFile", "set_value", 2504492430L, 3,
        listOf(SArg.Text(draft.section), SArg.Text(STATE_KEY),
            SArg.Entries(encoded.entries, encoded.keyBuiltin, encoded.valueBuiltin, rejectDuplicateKeys = true)))
}
