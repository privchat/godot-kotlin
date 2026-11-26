package test.project

import godot.api.ConfigFile
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2i

@Tool
class KotlinEditorLayout : EditorPlugin() {
    private val pluginId = StringName("layout_plugin_id")
    private val draft = StringName("layout_draft")
    private val captured = StringName("layout_captured")
    private val restored = StringName("layout_restored")
    private val positionKey = StringName("layout_position")
    private val rejected = StringName("layout_rejected")
    private val section = "GodotKotlinLayoutParity"

    fun kotlin_state(): String = "script=KotlinEditorLayout"

    override fun _enter_tree() = Engine.setMeta(pluginId, instanceId)

    fun _get_window_layout(configuration: ConfigFile) {
        val revision = Engine.getMeta(draft, "") as? String ?: return
        if (revision.isEmpty()) return
        configuration.setValue(section, "revision", revision)
        configuration.setValue(section, "position", Vector2i(-12, 27))
        Engine.setMeta(captured, revision)
    }

    fun _set_window_layout(configuration: ConfigFile) {
        if (!configuration.hasSectionKey(section, "revision")) return
        val revision = configuration.getValue(section, "revision", "") as? String
        val position = configuration.getValue(section, "position", "") as? Vector2i
        if (revision.isNullOrEmpty() || position == null) {
            Engine.setMeta(rejected, true)
            return
        }
        Engine.setMeta(restored, revision)
        Engine.setMeta(positionKey, position)
    }
}
