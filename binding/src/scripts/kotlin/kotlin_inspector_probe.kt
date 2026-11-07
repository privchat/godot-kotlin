// Matrix 3.9 (P5-172) — an EditorInspectorPlugin in Kotlin, registered by kotlin_inspector_host.kt: when the inspector
// edits an object it asks `_can_handle` (only Sprite2D here), then `_parse_begin` (adds a Label through
// `add_custom_control`, which the inspector takes over), `_parse_property` per property (noted for `position`) and
// `_parse_end`. Callbacks go to the Engine object's metadata (`kotlin_inspector_events`).
package test.project

import godot.api.EditorInspectorPlugin
import godot.api.Engine
import godot.api.asLabel
import godot.api.getMeta
import godot.api.hasMeta
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinInspectorProbe : EditorInspectorPlugin() {
    private fun note(event: String) {
        val key = StringName("kotlin_inspector_events")
        val before = if (Engine.hasMeta(key)) Engine.getMeta(key).toString() else ""
        Engine.setMeta(key, if (before.isEmpty()) event else "$before;$event")
    }

    fun _can_handle(target: GodotObject?): Boolean {
        val handles = target?.className == "Sprite2D"
        note("can_handle:${target?.className}=$handles")
        return handles
    }

    fun _parse_begin(target: GodotObject?) {
        val label = Godot.instantiate("Label").asLabel()
        label.name = "KotlinInspectorLabel"
        label.text = "from Kotlin"
        addCustomControl(label)
        note("begin")
    }

    fun _parse_property(target: GodotObject?, type: Long, name: String, hintType: Long, hintString: String, usageFlags: Long, wide: Boolean): Boolean {
        if (name == "position") note("property:position")
        return false
    }

    fun _parse_end(target: GodotObject?) = note("end")

    fun kotlin_state(): String = "script=KotlinInspectorProbe"
}
