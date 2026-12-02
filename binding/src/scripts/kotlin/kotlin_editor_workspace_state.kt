package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.sceneFilePath
import godot.api.setMeta
import godot.scripting.EditorWorkspaceState
import godot.scripting.EditorWorkspaceValue
import godot.scripting.NodePath
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2

@Tool
class KotlinEditorWorkspaceState : EditorPlugin() {
    private val states = mutableMapOf<String, EditorWorkspaceState>()
    private val revision = StringName("revision")
    private val layout = StringName("layout")
    private val selected = StringName("selected")
    private val scroll = StringName("scroll")
    private val fields = StringName("fields")
    private var arrived = 0L
    private var accepted = 0L
    private var last = ""

    fun _get_plugin_name(): String = "TypedWorkspace145"

    override fun _enter_tree() {
        Engine.setMeta(StringName("typed_workspace_145_plugin"), instanceId)
    }

    fun _get_state(): EditorWorkspaceState =
        scenePath()?.let(states::get) ?: EditorWorkspaceState.empty()

    fun _set_state(state: EditorWorkspaceState) {
        arrived++
        val path = scenePath() ?: return
        val marker = marker(state)
        if (marker.isEmpty()) return
        states[path] = state
        accepted++
        last = marker
    }

    fun stage(value: String): Boolean {
        val path = scenePath() ?: return false
        val items = mutableListOf(
            EditorWorkspaceValue.Nil, EditorWorkspaceValue.Flag(true), EditorWorkspaceValue.Integer(9007199254740993L),
            EditorWorkspaceValue.Decimal(2.25), EditorWorkspaceValue.Text("备注🧭"),
        )
        val nested = mutableMapOf(
            selected to EditorWorkspaceValue.Path(NodePath("Anchor")),
            scroll to EditorWorkspaceValue.Point(Vector2(1.25, -2.5)),
            fields to EditorWorkspaceValue.Sequence(items),
        )
        val draft = mutableMapOf(
            revision to EditorWorkspaceValue.Name(StringName(value)),
            layout to EditorWorkspaceValue.Table(nested),
        )
        val snapshot = EditorWorkspaceState.copyOf(draft) ?: return false
        items.clear()
        nested.clear()
        draft.clear()
        states[path] = snapshot
        return marker(snapshot) == value
    }

    fun reject_drafts(): Boolean {
        val cyclic = mutableListOf<EditorWorkspaceValue>()
        val loop = EditorWorkspaceValue.Sequence(cyclic)
        cyclic.add(loop)
        val large = EditorWorkspaceValue.Sequence(List(257) { EditorWorkspaceValue.Nil })
        val cycleRefused = EditorWorkspaceState.copyOf(mapOf(layout to loop)) == null
        val sizeRefused = EditorWorkspaceState.copyOf(mapOf(layout to large)) == null
        val floatRefused = EditorWorkspaceState.copyOf(mapOf(layout to EditorWorkspaceValue.Decimal(Double.NaN))) == null
        return cycleRefused && sizeRefused && floatRefused
    }

    fun received_count(): Long = arrived
    fun restored_count(): Long = accepted
    fun last_restored(): String = last

    private fun scenePath(): String? = EditorInterface.getEditedSceneRoot()?.sceneFilePath

    private fun marker(state: EditorWorkspaceState): String {
        val name = (state[revision] as? EditorWorkspaceValue.Name)?.value?.text ?: return ""
        val record = (state[layout] as? EditorWorkspaceValue.Table)?.values ?: return ""
        if (record[selected] != EditorWorkspaceValue.Path(NodePath("Anchor")) ||
            record[scroll] != EditorWorkspaceValue.Point(Vector2(1.25, -2.5))
        ) return ""
        val items = (record[fields] as? EditorWorkspaceValue.Sequence)?.values ?: return ""
        return if (items == listOf(
                EditorWorkspaceValue.Nil, EditorWorkspaceValue.Flag(true), EditorWorkspaceValue.Integer(9007199254740993L),
                EditorWorkspaceValue.Decimal(2.25), EditorWorkspaceValue.Text("备注🧭"),
            )
        ) name else ""
    }
}
