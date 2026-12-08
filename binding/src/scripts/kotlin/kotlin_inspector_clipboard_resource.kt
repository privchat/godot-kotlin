package test.project

import godot.api.EditorInspector
import godot.api.EditorProperty
import godot.api.Resource
import godot.api.VariantType
import godot.api.getMeta
import godot.scripting.FileDictionarySnapshot
import godot.scripting.InspectorTypedArraySnapshot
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
    private var typedArray: InspectorTypedArraySnapshot? = null
    private var scriptDictionary: FileDictionarySnapshot? = null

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
        val groups = root[StringName("groups")] as? InspectorTypedArraySnapshot ?: return false
        val empty = root[StringName("empty")] as? InspectorTypedArraySnapshot ?: return false
        val resources = root[StringName("resources")] as? InspectorTypedArraySnapshot ?: return false
        val item = groups.singleOrNull() as? FileDictionarySnapshot ?: return false
        val ref = compositeResource() ?: return false
        val packed = item[StringName("packed")] as? PackedArray ?: return false
        return root.keyType == VariantType.STRING_NAME && root.valueType == VariantType.NIL &&
            groups.elementType == VariantType.DICTIONARY && empty.elementType == VariantType.INT && empty.isEmpty() &&
            resources.elementType == VariantType.OBJECT && resources.elementClassName == "Resource" &&
            resources.size == 3 && resources[0] === ref && resources[1] == null && resources[2] === ref &&
            item.keyType == VariantType.STRING_NAME && item.valueType == VariantType.NIL &&
            item[StringName("mesh")] === ref && ref.ownsReference &&
            item[StringName("label")] == StringName("原始值") &&
            packed.variantType == VariantType.PACKED_BYTE_ARRAY && packed == listOf(0L, 128L, 255L) &&
            root[StringName("revision")] == 9_007_199_254_740_993L
    }

    fun composite_tag(): Long = compositeResource()?.getMeta(StringName("clip_tag")) as? Long ?: -1L

    fun copy_typed_array(): Boolean {
        val snapshot = EditorInspector.getPropertyClipboardSnapshot(this) as? InspectorTypedArraySnapshot
        typedArray = snapshot
        return snapshot?.elementType == VariantType.INT && snapshot == listOf(9007199254740993L, Long.MIN_VALUE)
    }

    fun replay_typed_array(): Boolean {
        val snapshot = typedArray ?: return false
        EditorInspector.setPropertyClipboardSnapshot(snapshot)
        typedArray = null
        return true
    }

    fun copy_script_array(): Boolean {
        val snapshot = EditorInspector.getPropertyClipboardSnapshot(this) as? InspectorTypedArraySnapshot ?: return false
        typedArray = snapshot
        val first = snapshot.firstOrNull() as? RefCounted ?: return false
        return snapshot.elementType == VariantType.OBJECT && snapshot.elementClassName == "Resource" &&
            snapshot.elementScript?.ownsReference == true && first.ownsReference &&
            snapshot.size == 3 && snapshot[1] == null && snapshot[2] === first
    }

    fun replay_script_array(): Boolean {
        val snapshot = typedArray ?: return false
        EditorInspector.setPropertyClipboardSnapshot(snapshot)
        return true
    }

    fun rejects_script_replay(dropSchema: Boolean): Boolean {
        if (dropSchema) typedArray?.elementScript?.release()
        return try {
            replay_script_array()
            false
        } catch (failure: IllegalStateException) {
            failure.message?.contains("Variant serialization") == true
        }
    }

    fun release_script_array() {
        val snapshot = typedArray ?: return
        (snapshot.firstOrNull() as? RefCounted)?.release()
        snapshot.elementScript?.release()
        typedArray = null
    }

    fun copy_script_dictionary(): Boolean {
        val snapshot = EditorInspector.getPropertyClipboardSnapshot(this) as? FileDictionarySnapshot ?: return false
        scriptDictionary = snapshot
        val entry = snapshot.entries.singleOrNull() ?: return false
        return snapshot.keyType == VariantType.OBJECT && snapshot.valueType == VariantType.OBJECT &&
            snapshot.keyClassName == "Resource" && snapshot.valueClassName == "Resource" &&
            snapshot.keyScript?.ownsReference == true && snapshot.keyScript === snapshot.valueScript &&
            (entry.key as? RefCounted)?.ownsReference == true && (entry.value as? RefCounted)?.ownsReference == true
    }

    fun replay_script_dictionary(): Boolean {
        val snapshot = scriptDictionary ?: return false
        EditorInspector.setPropertyClipboardSnapshot(snapshot)
        return true
    }

    fun rejects_dictionary_replay(dropSchema: Boolean): Boolean {
        if (dropSchema) scriptDictionary?.keyScript?.release()
        return try {
            replay_script_dictionary()
            false
        } catch (failure: IllegalStateException) {
            failure.message?.contains("Variant serialization") == true
        }
    }

    fun release_script_dictionary() {
        val snapshot = scriptDictionary ?: return
        val entry = snapshot.entries.singleOrNull()
        (entry?.key as? RefCounted)?.release()
        (entry?.value as? RefCounted)?.release()
        snapshot.keyScript?.release()
        if (snapshot.valueScript !== snapshot.keyScript) snapshot.valueScript?.release()
        scriptDictionary = null
    }

    fun refuses_unsupported_array(): Boolean = try {
        EditorInspector.getPropertyClipboardSnapshot(this)
        false
    } catch (failure: IllegalStateException) {
        failure.message?.contains("ARRAY Variant") == true
    }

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
