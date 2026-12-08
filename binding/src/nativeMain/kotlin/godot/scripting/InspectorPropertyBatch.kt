@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.EditorInspectorPlugin
import godot.api.EditorInterface
import godot.api.EditorProperty
import godot.api.EditorUndoRedoManager
import godot.api.Engine
import godot.api.PropertyUsageFlags
import godot.api.Thread
import godot.api.getParent
import godot.api.getPropertyList
import godot.api.hasConnections
import godot.binding.CValue
import godot.binding.MathPropValue
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.containerValue
import godot.binding.liveObjectId
import godot.binding.packedSArg
import godot.binding.signalArgument
import godot.gdext.*

/** One proposal for a field registered to the Inspector row. */
data class InspectorPropertyEdit(val property: StringName, val value: Any?)

/**
 * A single Inspector row spanning several editable fields. The handle borrows identities from the editor and
 * becomes unusable when the row is removed, switched to another object, or made read-only.
 */
class InspectorPropertyBatch internal constructor(
    private val rowId: Long,
    private val targetId: Long,
    private val properties: List<StringName>,
    private val label: String,
) {
    /**
     * Validate the whole row before asking the Inspector to commit its native undo action. Each registered field
     * must appear once; proposals are applied in registration order. Native setter semantics still apply.
     * Packed byte and Int32 elements must fit the engine's widths. Floating and math values must remain finite
     * in their native representation.
     * Text values containing NUL or starting with a byte-order mark are refused before native conversion.
     * Call outside manually opened actions. Godot does not expose a context-free action with no operations yet.
     * A global redo entry is also refused because it can be an uncommitted global action on beta3.
     */
    fun commit(edits: List<InspectorPropertyEdit>): Boolean {
        if (!Thread.isMainThread() || !Engine.isEditorHint() || edits.size != properties.size ||
            !NodeAccess.isClassOf(rowId, "EditorProperty") || !NodeAccess.isAlive(targetId)
        ) return false
        val byProperty = edits.associateBy(InspectorPropertyEdit::property)
        if (byProperty.size != properties.size) return false
        val expected = inspectorEditableTypes(targetId, properties) ?: return false
        val values = ArrayList<CValue>(properties.size)
        for ((index, property) in properties.withIndex()) {
            val edit = byProperty[property] ?: return false
            val snapshot = inspectorEditValue(edit.value, expected[index]) ?: return false
            values.add(snapshot)
        }
        if (!NodeAccess.isClassOf(rowId, "EditorProperty") || !NodeAccess.isAlive(targetId)) return false
        val row = EditorProperty.wrap(rowId)
        if (row.isReadOnly() || !row.hasConnections(StringName(MULTIPLE_CHANGED)) ||
            inspectorTarget(rowId, "EditorProperty") != targetId
        ) return false
        var parent = row.getParent()
        while (parent != null && !NodeAccess.isClassOf(parent.instanceId, "EditorInspector")) {
            parent = parent.getParent()
        }
        if (parent == null || inspectorTarget(parent.instanceId, "EditorInspector") != targetId) return false

        val history = EditorInterface.getEditorUndoRedo() ?: return false
        val globalId = EditorUndoRedoManager.SpecialHistory.GLOBAL_HISTORY.value
        if (history.isCommittingAction() || history.getObjectHistoryId(history) != globalId) return false
        val globalHistory = history.getHistoryUndoRedo(globalId) ?: return false
        // An assigned global action also looks like a redo entry until committed.
        if (globalHistory.hasRedo()) return false
        val input = listOf(
            packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, properties.map(StringName::text)),
            SArg.Items(values),
            // beta3's Inspector connects a native callable whose changing flag has no bound default.
            SArg.Flag(false),
        )
        var opened = false
        try {
            NodeAccess.emitSignal(rowId, MULTIPLE_CHANGED, input) {
                history.createAction(label, customContext = GodotObject.wrap(targetId))
                opened = true
            }
        } finally {
            if (opened) history.commitAction()
        }
        return true
    }
}

/**
 * Call during the Inspector plugin's parse callback. Supported fields hold non-reference scalar, math, or packed
 * values with known Variant types. The editor takes ownership of the supplied, unparented row.
 */
fun EditorInspectorPlugin.addPropertyBatch(
    target: GodotObject,
    label: String,
    properties: List<StringName>,
    row: EditorProperty,
): InspectorPropertyBatch? {
    if (!Thread.isMainThread() || !Engine.isEditorHint() || properties.size < 2 || label.isBlank() ||
        properties.any { it.text.isEmpty() || '\u0000' in it.text } || properties.toSet().size != properties.size ||
        !NodeAccess.isAlive(target.instanceId) || !NodeAccess.isClassOf(row.instanceId, "EditorProperty") ||
        row.getParent() != null
    ) return null
    val fields = properties.toList()
    if (inspectorEditableTypes(target.instanceId, fields) == null) return null
    addPropertyEditorForMultipleProperties(label, fields.map(StringName::text), row)
    return InspectorPropertyBatch(row.instanceId, target.instanceId, fields, label)
}

private const val MULTIPLE_CHANGED = "multiple_properties_changed"

internal fun inspectorTarget(id: Long, type: String): Long? {
    var target: Long? = null
    NodeAccess.callGenerated(id, type, "get_edited_object", 2050059866L, 0, emptyList(),
        consumeRaw = { target = liveObjectId(it) })
    return target
}

internal fun inspectorEditableTypes(id: Long, properties: List<StringName>): List<Long>? {
    val descriptors = GodotObject.wrap(id).getPropertyList()
    return properties.map { property ->
        val descriptor = descriptors.singleOrNull { it["name"] == property.text || it["name"] == property } ?: return null
        val usage = descriptor["usage"] as? Long ?: return null
        val type = descriptor["type"] as? Long ?: return null
        if (usage and PropertyUsageFlags.EDITOR.value == 0L || usage and PropertyUsageFlags.READ_ONLY.value != 0L ||
            type !in batchEditTypes
        ) return null
        type
    }
}

private val batchEditTypes = setOf(
    GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_FLOAT,
    GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_NODE_PATH,
).map { it.toLong() }.toSet() +
    godot.binding.MathKind.entries.map { it.variantType.toLong() } +
    godot.binding.packedTypes.map { it.toLong() }

internal fun inspectorEditValue(value: Any?, expected: Long): CValue? {
    val snapshot = when (value) {
        is PackedArray -> packedSArg(value.type, value.values)
        is PackedByteArray -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, value.values.map(UByte::toLong))
        is PackedInt32Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, value.values.map(Int::toLong))
        is PackedInt64Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, value.values)
        is PackedFloat32Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, value.values.map(Float::toDouble))
        is PackedFloat64Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, value.values)
        is PackedStringArray -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, value.values)
        is PackedVector2Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, value.values)
        is PackedVector3Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, value.values)
        is PackedVector4Array -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, value.values)
        is PackedColorArray -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, value.values)
        null, is List<*>, is Map<*, *> -> return null
        else -> signalArgument(value)
    }
    val type = when (snapshot) {
        is SArg.Flag -> GDEXTENSION_VARIANT_TYPE_BOOL
        is SArg.Number -> GDEXTENSION_VARIANT_TYPE_INT
        is SArg.Decimal -> if (snapshot.value.isFinite()) GDEXTENSION_VARIANT_TYPE_FLOAT else return null
        is SArg.Text -> if (inspectorTextFits(snapshot.value)) GDEXTENSION_VARIANT_TYPE_STRING else return null
        is SArg.Name -> if (inspectorTextFits(snapshot.value)) GDEXTENSION_VARIANT_TYPE_STRING_NAME else return null
        is SArg.Path -> if (inspectorTextFits(snapshot.path)) GDEXTENSION_VARIANT_TYPE_NODE_PATH else return null
        is SArg.Math -> {
            if (!snapshot.mathKind.integer && snapshot.components.any { !it.toFloat().isFinite() }) return null
            snapshot.mathKind.variantType
        }
        is SArg.Packed -> if (inspectorPackedValuesFit(snapshot)) snapshot.packedType else return null
        else -> return null
    }
    if (type.toLong() != expected) return null
    return when (snapshot) {
        is SArg.Number -> CValue.Number(snapshot.value)
        is SArg.Packed -> CValue.Packed(snapshot.packedType, snapshot.items)
        else -> containerValue(value)
    }
}

private fun inspectorPackedValuesFit(snapshot: SArg.Packed): Boolean = when (snapshot.packedType) {
    GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY -> snapshot.items.all {
        (it as? CValue.Number)?.value?.let { value -> value in 0L..255L } == true
    }
    GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY -> snapshot.items.all {
        (it as? CValue.Number)?.value?.let { value -> value in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() } == true
    }
    GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY -> snapshot.items.all {
        (it as? CValue.Decimal)?.value?.toFloat()?.isFinite() == true
    }
    GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY -> snapshot.items.all {
        (it as? CValue.Decimal)?.value?.isFinite() == true
    }
    GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY -> snapshot.items.all {
        ((it as? CValue.Prop)?.value as? MathPropValue)?.components()?.all { component -> component.toFloat().isFinite() } == true
    }
    GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY -> snapshot.items.all { it is CValue.Number }
    GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY -> snapshot.items.all { it is CValue.Text && inspectorTextFits(it.value) }
    else -> false
}

// Godot's UTF-8 decoder stops at NUL and skips a leading BOM even when given the exact byte length.
private fun inspectorTextFits(value: String): Boolean = '\u0000' !in value && value.firstOrNull() != '\uFEFF'
