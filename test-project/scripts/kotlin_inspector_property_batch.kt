package test.project

import godot.api.EditorInspectorPlugin
import godot.api.asEditorProperty
import godot.api.hasMeta
import godot.scripting.Color
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.InspectorPropertyBatch
import godot.scripting.InspectorPropertyEdit
import godot.scripting.NodePath
import godot.scripting.PackedArray
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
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
    private val samplesKey = StringName("samples")
    private val bytesKey = StringName("bytes")
    private val integersKey = StringName("integers")
    private val floatsKey = StringName("floats")
    private val doublesKey = StringName("doubles")
    private val pointsKey = StringName("points")
    private val textKey = StringName("authored_text")
    private val nameKey = StringName("authored_name")
    private val pathKey = StringName("authored_path")
    private val keys = listOf(positionKey, colorKey, labelsKey, revisionKey, samplesKey,
        bytesKey, integersKey, floatsKey, doublesKey, pointsKey, textKey, nameKey, pathKey)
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
        val labels = listOf("second", "", probeText(mode, "labels", "完"))
        val samples = listOf(Long.MIN_VALUE, 9007199254740995L, Long.MAX_VALUE)
        val byte = when (mode) {
            "byte_low" -> -1L
            "byte_high" -> 256L
            else -> 255L
        }
        val integer = when (mode) {
            "int_low" -> Int.MIN_VALUE.toLong() - 1L
            "int_high" -> Int.MAX_VALUE.toLong() + 1L
            else -> Int.MAX_VALUE.toLong()
        }
        val float = when (mode) {
            "float_overflow" -> Double.MAX_VALUE
            "float_nan" -> Double.NaN
            else -> 16777216.0
        }
        val double = if (mode == "double_infinity") Double.NEGATIVE_INFINITY else 9007199254740992.0
        val point = if (mode == "point_overflow") Double.MAX_VALUE else -3.25
        return batch?.commit(listOf(
            InspectorPropertyEdit(
                if (mode == "duplicate") revisionKey else labelsKey,
                if (mode == "typed_labels") PackedStringArray(labels) else PackedArray.strings(labels),
            ),
            InspectorPropertyEdit(positionKey, Vector2(delta, -3.5)),
            InspectorPropertyEdit(colorKey, Color(0.25, 0.5, 0.75, 1.0)),
            InspectorPropertyEdit(revisionKey, if (mode == "wrong") StringName("wrong") else 9007199254740994L),
            InspectorPropertyEdit(samplesKey, when (mode) {
                "wrong_packed" -> PackedInt32Array(listOf(1, 2, 3))
                "unpacked" -> samples
                else -> PackedInt64Array(samples)
            }),
            InspectorPropertyEdit(bytesKey, PackedArray.bytes(listOf(0L, byte))),
            InspectorPropertyEdit(integersKey, PackedArray.int32(listOf(Int.MIN_VALUE.toLong(), integer))),
            InspectorPropertyEdit(floatsKey, PackedArray.float32(listOf(0.125, float))),
            InspectorPropertyEdit(doublesKey, PackedArray.float64(listOf(-0.125, double))),
            InspectorPropertyEdit(pointsKey, PackedArray.vector2(listOf(Vector2(point, 0.5)))),
            InspectorPropertyEdit(textKey, probeText(mode, "text", "编辑\uFEFF🙂")),
            InspectorPropertyEdit(nameKey, StringName(probeText(mode, "name", "帧名"))),
            InspectorPropertyEdit(pathKey, NodePath(probeText(mode, "path", "Root/入口:属性"))),
        )) == true
    }

    private fun probeText(mode: String, field: String, value: String): String = when (mode) {
        field + "_nul" -> "$value\u0000tail"
        field + "_bom" -> "\uFEFF$value"
        else -> value
    }
}
