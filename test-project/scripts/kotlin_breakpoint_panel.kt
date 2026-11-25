package test.project

import godot.api.EditorDebuggerPlugin
import godot.api.Engine
import godot.api.Script
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinBreakpointPanel : EditorDebuggerPlugin() {
    private val traceKey = StringName("publication_breakpoint_events")

    fun kotlin_state(): String = "script=KotlinBreakpointPanel"

    fun _goto_script_line(script: Script?, line: Long) {
        val path = script?.resourcePath ?: return
        record("goto:$path:$line;")
    }

    fun _breakpoint_set_in_tree(script: Script?, line: Long, enabled: Boolean) {
        val path = script?.resourcePath ?: return
        record("set:$path:$line:$enabled;")
    }

    fun _breakpoints_cleared_in_tree() {
        record("clear;")
    }

    private fun record(event: String) {
        val trace = Engine.getMeta(traceKey, "") as? String ?: ""
        Engine.setMeta(traceKey, trace + event)
    }
}
