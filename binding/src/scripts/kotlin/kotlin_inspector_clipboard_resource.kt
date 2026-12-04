package test.project

import godot.api.EditorInspector
import godot.api.EditorProperty
import godot.api.Resource
import godot.api.getMeta
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.getPropertyClipboardResource

@Tool
class KotlinInspectorClipboardResource : Node() {
    private var held: Resource? = null

    fun copy_value(): Long {
        held?.release()
        val value = EditorInspector.getPropertyClipboardResource(this)
        held = value
        return value?.instanceId ?: 0L
    }

    fun copied_tag(): Long = held?.getMeta(StringName("clip_tag")) as? Long ?: -1L

    fun paste_value(row: EditorProperty): Boolean {
        val value = held ?: return false
        val property = row.getEditedProperty()
        if (property.text != "mesh" || row.isReadOnly()) return false
        row.emitChanged(property, value)
        return true
    }

    fun release_value() {
        held?.release()
        held = null
    }

    fun legacy_refused(): Boolean = try {
        EditorInspector.getPropertyClipboard()
        false
    } catch (failure: IllegalStateException) {
        failure.message?.contains("answered a RefCounted inside a Variant") == true
    }

    fun refuses_non_resource(): Boolean = EditorInspector.getPropertyClipboardResource(this) == null
}
