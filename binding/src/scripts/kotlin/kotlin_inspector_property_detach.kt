package test.project

import godot.api.Control
import godot.api.EditorProperty
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinInspectorPropertyDetach : Node() {
    fun bind_target(row: EditorProperty, target: GodotObject, property: StringName) =
        row.setObjectAndProperty(target, property)

    fun clear_target(row: EditorProperty) = row.setObjectAndProperty(null, StringName(""))

    fun bind_layout(row: EditorProperty, control: Control) {
        row.setBottomEditor(control)
        row.setLabelReference(control)
    }

    fun clear_layout(row: EditorProperty) {
        row.setBottomEditor(null)
        row.setLabelReference(null)
    }
}
