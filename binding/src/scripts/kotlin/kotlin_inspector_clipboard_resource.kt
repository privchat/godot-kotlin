package test.project

import godot.api.EditorInspector
import godot.api.EditorProperty
import godot.api.Resource
import godot.api.VariantType
import godot.api.getMeta
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.getPropertyClipboardResource
import godot.scripting.getPropertyClipboardSnapshot
import godot.scripting.setPropertyClipboardSnapshot

@Tool
class KotlinInspectorClipboardResource : Node() {
    private var held: Resource? = null
    private var composite: FileDictionarySnapshot? = null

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

    fun copy_composite(): Long {
        release_composite()
        composite = EditorInspector.getPropertyClipboardSnapshot(this) as? FileDictionarySnapshot
        return compositeResource()?.instanceId ?: 0L
    }

    fun composite_exact(): Boolean {
        val root = composite ?: return false
        val groups = root[StringName("groups")] as? List<*> ?: return false
        val item = groups.singleOrNull() as? FileDictionarySnapshot ?: return false
        val ref = compositeResource() ?: return false
        val packed = item[StringName("packed")] as? PackedArray ?: return false
        return root.keyType == VariantType.STRING_NAME && root.valueType == VariantType.NIL &&
            item.keyType == VariantType.STRING_NAME && item.valueType == VariantType.NIL &&
            item[StringName("mesh")] === ref && ref.ownsReference &&
            item[StringName("label")] == StringName("原始值") &&
            packed.variantType == VariantType.PACKED_BYTE_ARRAY && packed == listOf(0L, 128L, 255L) &&
            root[StringName("revision")] == 9_007_199_254_740_993L
    }

    fun composite_tag(): Long = compositeResource()?.getMeta(StringName("clip_tag")) as? Long ?: -1L

    fun replay_composite(): Boolean {
        val snapshot = composite ?: return false
        EditorInspector.setPropertyClipboardSnapshot(snapshot)
        return true
    }

    fun generated_replay_refused(): Boolean {
        val snapshot = composite ?: return false
        return try {
            EditorInspector.setPropertyClipboard(snapshot)
            false
        } catch (expected: IllegalStateException) {
            expected.message?.contains("has no Variant spelling") == true
        }
    }

    fun reject_released_replay(): Boolean {
        val snapshot = composite ?: return false
        compositeResource()?.release()
        return try {
            EditorInspector.setPropertyClipboardSnapshot(snapshot)
            false
        } catch (expected: IllegalStateException) {
            expected.message?.contains("Variant serialization") == true
        }
    }

    fun release_composite() {
        compositeResource()?.release()
        composite = null
    }

    private fun compositeResource(): RefCounted? = composite?.get(StringName("mesh")) as? RefCounted

    fun legacy_refused(): Boolean = try {
        EditorInspector.getPropertyClipboard()
        false
    } catch (failure: IllegalStateException) {
        failure.message?.contains("answered a RefCounted inside a Variant") == true
    }

    fun refuses_non_resource(): Boolean = EditorInspector.getPropertyClipboardResource(this) == null
}
