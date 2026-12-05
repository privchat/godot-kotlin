package test.project

import godot.api.EditorDock
import godot.scripting.EditorDockLayoutDraft
import godot.scripting.EditorDockLayoutSnapshot
import godot.scripting.EditorWorkspaceValue
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.Color
import godot.scripting.Transform2D

@Tool
class KotlinEditorDockLayout : EditorDock() {
    private val revision = StringName("revision")
    private val positionKey = StringName("position")
    private val accent = StringName("accent")
    private val transform = StringName("transform")
    private var marker = ""
    private var bad = false
    private var saves = 0L
    private var loads = 0L
    private var lastDraft: EditorDockLayoutDraft? = null
    private var lastRestored = ""
    private var lastSection = ""

    fun stage(value: String, malformed: Boolean) {
        marker = value
        bad = malformed
    }

    fun saved_count(): Long = saves
    fun loaded_count(): Long = loads
    fun restored(): String = lastRestored
    fun observed_section(): String = lastSection
    fun closed_draft(): Boolean = lastDraft?.replaceState(values("late")) == false

    fun _save_layout_to_config(draft: EditorDockLayoutDraft, section: String) {
        if (marker.isEmpty()) return
        lastDraft = draft
        lastSection = section
        if (!draft.replaceState(values(marker))) return
        if (bad && draft.replaceState(mapOf(accent to EditorWorkspaceValue.Color(Color(Double.MAX_VALUE, 0.0, 0.0))))) return
        saves++
    }

    fun _load_layout_from_config(snapshot: EditorDockLayoutSnapshot, section: String) {
        loads++
        lastSection = section
        val state = snapshot.state ?: return
        if (state[positionKey] != EditorWorkspaceValue.Point(Vector2(1.25, -2.5))) return
        if (state[accent] != EditorWorkspaceValue.Color(Color(1.5, 0.25, 0.5)) ||
            state[transform] != EditorWorkspaceValue.Transform2D(Transform2D(0.0, 1.0, -1.0, 0.0, 2.5, -4.0))
        ) return
        lastRestored = (state[revision] as? EditorWorkspaceValue.Name)?.value?.text.orEmpty()
    }

    private fun values(value: String) = mapOf(
        revision to EditorWorkspaceValue.Name(StringName(value)),
        positionKey to EditorWorkspaceValue.Point(Vector2(1.25, -2.5)),
        accent to EditorWorkspaceValue.Color(Color(1.5, 0.25, 0.5)),
        transform to EditorWorkspaceValue.Transform2D(Transform2D(0.0, 1.0, -1.0, 0.0, 2.5, -4.0)),
    )
}
