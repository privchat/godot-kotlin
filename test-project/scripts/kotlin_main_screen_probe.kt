// Matrix 3.9 (P5-171) — a main-screen editor plugin in Kotlin: `_has_main_screen()` answers true, so the editor gives it
// a main-screen tab named by `_get_plugin_name()` with `_get_plugin_icon()`'s icon. The plugin adds its control under
// `EditorInterface.get_editor_main_screen()` during `_enter_tree`; in 4.8 the legacy main-screen container moves that
// child into a new EditorDock titled with the plugin's name, whose visibility then follows the selected main screen
// (editor/editor_main_screen.cpp `LegacyMainScreenContainer::add_child_notify`). Switching screens emits the plugin's
// `main_screen_changed`, connected here to a Kotlin closure. Callbacks go to the Engine object's `kotlin_main_events`.
package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.Label
import godot.api.asLabel
import godot.api.getMeta
import godot.api.hasMeta
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinMainScreenProbe : EditorPlugin() {
    private var screen: Label? = null

    private fun note(event: String) {
        val key = StringName("kotlin_main_events")
        val before = if (Engine.hasMeta(key)) Engine.getMeta(key).toString() else ""
        Engine.setMeta(key, if (before.isEmpty()) event else "$before;$event")
    }

    override fun _enter_tree() {
        note("enter")
        val made = Godot.instantiate("Label").asLabel()
        made.name = "KotlinMainScreen"
        made.text = "Kotlin main screen"
        made.visible = false
        requireNotNull(EditorInterface.getEditorMainScreen()).addChild(made)
        screen = made
        Godot.connectArgs(this, "main_screen_changed", this) { args -> note("screen:${args.string(0)}") }
    }

    override fun _exit_tree() {
        screen?.free()
        screen = null
        note("exit")
    }

    fun _enable_plugin() = note("enable")

    fun _disable_plugin() = note("disable")

    fun _has_main_screen(): Boolean = true

    fun _get_plugin_name(): String = "KotlinMain"

    /** The editor theme's own Node icon: borrowed from the theme, which keeps it alive. */
    fun _get_plugin_icon(): Any? {
        note("icon")
        val base = EditorInterface.getBaseControl() ?: return null
        val icon = base.getThemeIcon(this, StringName("Node"), StringName("EditorIcons"))
        icon?.release()
        return icon
    }

    fun _make_visible(visible: Boolean) {
        screen?.visible = visible
        note("visible:$visible")
    }

    fun kotlin_state(): String = "script=KotlinMainScreenProbe screen=${screen != null}"
}
