// Matrix 3.x (P5-169) — an editor plugin written in Kotlin: a `@Tool` class deriving from EditorPlugin, enabled through
// the engine's normal path (an addon's plugin.cfg naming this script, `EditorInterface.set_plugin_enabled`). On entering
// the tree it adds a toolbar button and a Tool-menu item (a Callable handout it owns); on leaving it removes and frees
// both. Every callback is recorded on the Engine object's metadata (`kotlin_plugin_events`), which the driver reads.
package test.project

import godot.api.Button
import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.asButton
import godot.api.getMeta
import godot.api.hasMeta
import godot.api.setMeta
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinPluginProbe : EditorPlugin() {
    private var button: Button? = null
    private var menuAction: Callable? = null
    var handled = 0L

    private fun note(event: String) {
        val key = StringName("kotlin_plugin_events")
        val before = if (Engine.hasMeta(key)) Engine.getMeta(key).toString() else ""
        Engine.setMeta(key, if (before.isEmpty()) event else "$before;$event")
    }

    override fun _enter_tree() {
        check(getEditorInterface() === EditorInterface)
        note("enter")
        val made = Godot.instantiate("Button").asButton()
        made.name = "KotlinPluginButton"
        made.text = "Kotlin"
        addControlToContainer(EditorPlugin.CustomControlContainer.TOOLBAR, made)
        button = made
        val action = Godot.makeCallable(this, "kotlin_menu") { note("menu") }
        menuAction = action
        addToolMenuItem("Kotlin probe item", action)
    }

    override fun _exit_tree() {
        removeToolMenuItem("Kotlin probe item")
        menuAction?.release()
        menuAction = null
        button?.let { made ->
            removeControlFromContainer(EditorPlugin.CustomControlContainer.TOOLBAR, made)
            made.free()
        }
        button = null
        note("exit")
    }

    fun _enable_plugin() = note("enable")

    fun _disable_plugin() = note("disable")

    fun _get_plugin_name(): String = "KotlinProbe"

    fun _has_main_screen(): Boolean = false

    fun _handles(target: GodotObject?): Boolean {
        handled++
        return false
    }

    fun kotlin_state(): String = "script=KotlinPluginProbe button=${button != null} menu=${menuAction != null}"
}
