package test.project

import godot.api.EditorInspector
import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.Tool

@Tool
class KotlinEditorInspectorClear : EditorPlugin() {
    fun inspect_target(target: GodotObject?, inspectorOnly: Boolean) =
        EditorInterface.inspectObject(target, "", inspectorOnly)

    fun edit_target(inspector: EditorInspector, target: GodotObject?) = inspector.edit(target)

    fun edit_node_target(target: Node?) = EditorInterface.editNode(target)
}
