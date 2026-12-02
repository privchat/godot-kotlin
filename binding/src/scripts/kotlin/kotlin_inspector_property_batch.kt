package test.project

import godot.api.EditorInspectorPlugin
import godot.api.asEditorProperty
import godot.api.hasMeta
import godot.scripting.Color
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.InspectorPropertyBatch
import godot.scripting.InspectorPropertyEdit
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.addPropertyBatch

@Tool
class KotlinInspectorPropertyBatch : EditorInspectorPlugin() {
    private val marker = StringName("batch_r150")
    private val positionKey = StringName("position")
    private val colorKey = StringName("modulate")
    private val labelsKey = StringName("labels")
    private val revisionKey = StringName("revision")
    private val keys = listOf(positionKey, colorKey, labelsKey, revisionKey)
    private var batch: InspectorPropertyBatch? = null

    fun _can_handle(value: GodotObject?): Boolean = value?.hasMeta(marker) == true

    fun _parse_begin(value: GodotObject) {
        val row = Godot.instantiate("EditorProperty").asEditorProperty()
        row.name = "CombinedPropertyRow150"
        batch = addPropertyBatch(value, "Combined Properties", keys, row)
        if (batch == null) row.free()
    }

    fun _parse_property(value: GodotObject?, type: Long, name: String, hintType: Long, hintString: String,
        usageFlags: Long, wide: Boolean): Boolean = batch != null && keys.any { it.text == name }

    fun submit(mode: String): Boolean {
        val delta = if (mode == "nonfinite") Double.POSITIVE_INFINITY else 1.25
        return batch?.commit(listOf(
            InspectorPropertyEdit(if (mode == "duplicate") revisionKey else labelsKey, PackedStringArray(listOf("second", "", "完"))),
            InspectorPropertyEdit(positionKey, Vector2(delta, -3.5)),
            InspectorPropertyEdit(colorKey, Color(0.25, 0.5, 0.75, 1.0)),
            InspectorPropertyEdit(revisionKey, if (mode == "wrong") StringName("wrong") else 9007199254740994L),
        )) == true
    }
}
