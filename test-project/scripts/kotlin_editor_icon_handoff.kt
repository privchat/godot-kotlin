package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.Label
import godot.api.asGradientTexture2D
import godot.api.asLabel
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.EditorIconResult
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.prepareMainScreenIcon

private var previousEditorIcon: EditorIconResult? = null

@Tool
class KotlinEditorIconHandoff : EditorPlugin() {
    private var screen: Label? = null

    override fun _enter_tree() {
        note("outside_refused", prepareMainScreenIcon("GradientTexture2D") == null)
        val label = Godot.instantiate("Label").asLabel()
        label.name = "EditorIconHandoffScreen"
        screen = label
        requireNotNull(EditorInterface.getEditorMainScreen()).addChild(label)
    }

    override fun _exit_tree() {
        screen?.free()
        screen = null
    }

    fun _get_plugin_name(): String = "Node"
    fun _has_main_screen(): Boolean = true

    fun _get_plugin_icon(): EditorIconResult? {
        check(prepareMainScreenIcon("Theme") == null)
        check(prepareMainScreenIcon("GradientTexture2D") { texture ->
            note("rejected_id", texture.instanceId)
            false
        } == null)
        prepareMainScreenIcon("GradientTexture2D") {
            note("unused_id", it.instanceId)
            true
        }
        val round = Engine.getMeta(StringName("icon_handoff_round")) as Long
        if (round != 0L) {
            note("selected_id", 0L)
            return previousEditorIcon.also { previousEditorIcon = null }
        }
        val icon = prepareMainScreenIcon("GradientTexture2D") { texture ->
            val gradient = texture.asGradientTexture2D()
            gradient.setWidth(37L)
            gradient.setHeight(19L)
            note("selected_id", gradient.instanceId)
            true
        }
        previousEditorIcon = icon
        return icon
    }

    private fun note(name: String, value: Any) {
        Engine.setMeta(StringName("icon_handoff_" + name), value)
    }
}
