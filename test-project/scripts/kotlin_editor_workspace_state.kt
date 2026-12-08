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
import godot.scripting.Rect2
import godot.scripting.Vector4
import godot.scripting.Vector4i
import godot.scripting.Quaternion
import godot.scripting.Plane
import godot.scripting.AABB
import godot.scripting.Transform2D
import godot.scripting.Basis
import godot.scripting.Transform3D
import godot.scripting.Projection
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Rect2i
import godot.scripting.Color

@Tool
class KotlinEditorWorkspaceState : EditorPlugin() {
    private val states = mutableMapOf<String, EditorWorkspaceState>()
    private val revision = StringName("revision")
    private val layout = StringName("layout")
    private val selected = StringName("selected")
    private val scroll = StringName("scroll")
    private val fields = StringName("fields")
    private val math = StringName("math")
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
            math to EditorWorkspaceValue.Table(mathState()),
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
        val wide = EditorWorkspaceValue.Plane(Plane(1.0, 0.0, 0.0, Double.MAX_VALUE))
        val mathRefused = EditorWorkspaceState.copyOf(mapOf(layout to EditorWorkspaceValue.Sequence(listOf(wide)))) == null
        return cycleRefused && sizeRefused && floatRefused && mathRefused
    }

    fun received_count(): Long = arrived
    fun restored_count(): Long = accepted
    fun last_restored(): String = last

    private fun mathState(): Map<StringName, EditorWorkspaceValue> = mapOf(
        StringName("bounds") to EditorWorkspaceValue.Rect2(Rect2(0.25, -0.5, 4.0, 2.0)),
        StringName("weights") to EditorWorkspaceValue.Vector4(Vector4(-0.5, 0.25, 1.0, -2.0)),
        StringName("grid") to EditorWorkspaceValue.Vector4i(Vector4i(Int.MIN_VALUE, -3, 2, Int.MAX_VALUE)),
        StringName("rotation") to EditorWorkspaceValue.Quaternion(Quaternion(0.0, 0.0, 0.0, 1.0)),
        StringName("clip_plane") to EditorWorkspaceValue.Plane(Plane(1.0, 0.0, 0.0, -2.5)),
        StringName("volume") to EditorWorkspaceValue.AABB(AABB(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)),
        StringName("canvas") to EditorWorkspaceValue.Transform2D(Transform2D(1.0, 0.0, 0.0, 2.0, 3.0, -4.0)),
        StringName("axes") to EditorWorkspaceValue.Basis(Basis(1.0, 0.25, 0.0, 0.0, 2.0, 0.5, 0.5, 0.0, 3.0)),
        StringName("pose") to EditorWorkspaceValue.Transform3D(Transform3D(1.0, 0.25, 0.0, 0.0, 2.0, 0.5, 0.5, 0.0, 3.0, 2.0, -4.0, 6.25)),
        StringName("frustum") to EditorWorkspaceValue.Projection(Projection(Vector4(1.0, 0.0, 0.25, 0.0), Vector4(0.0, 2.0, 0.0, 0.0), Vector4(0.0, 0.0, 3.0, -1.0), Vector4(0.0, 0.0, -2.0, 1.0))),
        StringName("offset") to EditorWorkspaceValue.Point(Vector2(0.25, -0.5)),
        StringName("extent") to EditorWorkspaceValue.Vector2i(Vector2i(2, 3)),
        StringName("direction") to EditorWorkspaceValue.Vector3(Vector3(-1.0, 0.5, 0.25)),
        StringName("anchor") to EditorWorkspaceValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE)),
        StringName("region") to EditorWorkspaceValue.Rect2i(Rect2i(1, 2, 3, 4)),
        StringName("tint") to EditorWorkspaceValue.Color(Color(1.0, 0.0, 0.0, 1.0)),
    )

    private fun scenePath(): String? = EditorInterface.getEditedSceneRoot()?.sceneFilePath

    private fun marker(state: EditorWorkspaceState): String {
        val name = (state[revision] as? EditorWorkspaceValue.Name)?.value?.text ?: return ""
        val record = (state[layout] as? EditorWorkspaceValue.Table)?.values ?: return ""
        if (record[selected] != EditorWorkspaceValue.Path(NodePath("Anchor")) ||
            record[scroll] != EditorWorkspaceValue.Point(Vector2(1.25, -2.5))
        ) return ""
        if ((record[math] as? EditorWorkspaceValue.Table)?.values != mathState()) return ""
        val items = (record[fields] as? EditorWorkspaceValue.Sequence)?.values ?: return ""
        return if (items == listOf(
                EditorWorkspaceValue.Nil, EditorWorkspaceValue.Flag(true), EditorWorkspaceValue.Integer(9007199254740993L),
                EditorWorkspaceValue.Decimal(2.25), EditorWorkspaceValue.Text("备注🧭"),
            )
        ) name else ""
    }
}
