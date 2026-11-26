package test.project

import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.asResource
import godot.api.getClass
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.GodotObject
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinEditorInspection : EditorPlugin() {
    private fun tag(target: GodotObject?): String? =
        target?.takeIf { it.getClass() == "Resource" }?.asResource()?.resourceName
            ?.takeIf { it.startsWith("ParityInspect:") }?.removePrefix("ParityInspect:")?.takeIf { it == "A" || it == "B" || it == "refused" }

    private fun note(key: String, event: String) {
        val name = StringName(key)
        val before = Engine.getMeta(name).toString()
        Engine.setMeta(name, if (before.isEmpty()) event else "$before;$event")
    }

    fun _handles(target: GodotObject?): Boolean {
        val name = tag(target) ?: return false
        note("parity_inspection_handles", name)
        return name != "refused"
    }

    fun _edit(target: GodotObject?) {
        note("parity_inspection_events", "edit:${tag(target) ?: "none"}")
        Engine.setMeta(StringName("parity_inspection_id"), target?.instanceId ?: 0L)
    }

    fun _make_visible(visible: Boolean) = note("parity_inspection_events", "show:$visible")

    fun kotlin_state(): String = "script=KotlinEditorInspection"
}
