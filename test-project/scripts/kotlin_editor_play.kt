package test.project

import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinEditorPlay : EditorPlugin() {
    private val events = StringName("editor_play_events")
    private val mode = StringName("editor_play_mode")
    private val pluginId = StringName("editor_play_plugin_id")

    fun kotlin_state(): String = "script=KotlinEditorPlay"

    override fun _enter_tree() {
        Engine.setMeta(pluginId, instanceId)
        note("enter")
    }

    override fun _exit_tree() = note("exit")

    fun _enable_plugin() = note("enable")

    fun _disable_plugin() = note("disable")

    fun _build(): Boolean {
        val phase = Engine.getMeta(mode, "block") as? String ?: return false
        note("build:$phase")
        return phase == "run"
    }

    fun _run_scene(scene: String, args: PackedStringArray): PackedStringArray {
        val target = scene == "res://editor_play_game.tscn" && "--headless" in args.values
        note("args:$target")
        return if (target) PackedStringArray(args.values + listOf("--", "from-editor-plugin")) else args
    }

    fun _get_breakpoints(): PackedStringArray {
        note("breakpoints")
        return PackedStringArray(listOf("res://editor_play_game.gd:12"))
    }

    private fun note(value: String) {
        val trace = Engine.getMeta(events, "") as? String ?: ""
        Engine.setMeta(events, "$trace$value;")
    }
}
