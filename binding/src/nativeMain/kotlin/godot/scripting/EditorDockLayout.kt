package godot.scripting

import godot.api.Thread

/** A staged write to this dock's layout section, usable only inside its save callback. */
class EditorDockLayoutDraft internal constructor(internal val configId: Long, internal val section: String) {
    private var active = true
    private var refused = false
    private var pending: EditorWorkspaceState? = null

    /**
     * Stage a detached copy. A failed validation refuses the complete write, including any previously staged state.
     * The editor receives the latest valid state only after the callback completes normally.
     */
    fun replaceState(values: Map<StringName, EditorWorkspaceValue>): Boolean {
        if (!Thread.isMainThread() || !active || refused) return false
        val checked = EditorWorkspaceState.copyOf(values)
        if (checked == null) {
            refused = true
            pending = null
            return false
        }
        pending = checked
        return true
    }

    internal fun finish(): EditorWorkspaceState? {
        active = false
        val state = pending
        pending = null
        return state
    }
}

/** The detached state saved by this dock. A new dock has no stored state. */
class EditorDockLayoutSnapshot internal constructor(val state: EditorWorkspaceState?)
