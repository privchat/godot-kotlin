package test.project

import godot.api.EditorInspectorPlugin
import godot.api.ResourceLoader
import godot.api.VariantType
import godot.api.asEditorProperty
import godot.api.asLabel
import godot.api.hasMeta
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinAuthoredInspector : EditorInspectorPlugin() {
    fun kotlin_state(): String = "script=KotlinAuthoredInspector"

    fun _can_handle(target: GodotObject?): Boolean =
        target?.hasMeta(StringName("authored_inspector_target")) == true

    fun _parse_category(target: GodotObject?, category: String) {
        if (category == "Node") addLabel("AuthoredNodeCategory", "Category: $category")
    }

    fun _parse_group(target: GodotObject?, group: String) {
        if (group == "Authored Values") addLabel("AuthoredGroup", "Group: $group")
    }

    fun _parse_property(
        target: GodotObject?,
        type: Long,
        name: String,
        hintType: Long,
        hintString: String,
        usageFlags: Long,
        wide: Boolean,
    ): Boolean {
        if (type != VariantType.INT.value || (name != "score" && name != "frozen")) return false
        val script = ResourceLoader.load(this, "res://scripts/kotlin_authored_inspector_row.kt") ?: return false
        val row = Godot.instantiate("EditorProperty").asEditorProperty()
        try {
            row.setScript(script)
            addPropertyEditor(name, row)
        } catch (failure: Throwable) {
            row.free()
            throw failure
        } finally {
            script.release()
        }
        return true
    }

    private fun addLabel(name: String, text: String) {
        val label = Godot.instantiate("Label").asLabel()
        label.name = name
        label.text = text
        addCustomControl(label)
    }
}
