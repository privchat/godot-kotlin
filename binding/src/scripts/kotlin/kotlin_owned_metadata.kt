package test.project

import godot.api.VariantType
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.Callable
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.getMetaSnapshot
import godot.scripting.setMetaSnapshot

class KotlinOwnedMetadata : Node() {
    private var resource: RefCounted? = null
    private var action: Callable? = null
    private var typed: FileDictionarySnapshot? = null

    fun retain_metadata(source: GodotObject): Boolean {
        resource = source.getOwnedMeta(this, StringName("resource")) as? RefCounted
        action = source.getOwnedMeta(this, StringName("action")) as? Callable
        val fallback = source.getOwnedMeta(this, StringName("unknown"), 17L) == 17L
        val empty = source.getOwnedMeta(this, StringName("empty")) == null
        val node = source.getOwnedMeta(this, StringName("target")) as? GodotObject
        return resource?.ownsReference == true && action?.isValid() == true && fallback && empty &&
            node != null && node !is RefCounted && node.isAlive
    }

    fun refuse_ownerless(source: GodotObject): Boolean {
        val refusedResource = runCatching { source.getMeta(StringName("resource")) }.isFailure
        return refusedResource && (0 until 16).all {
            runCatching { source.getMeta(StringName("action")) }.isFailure
        }
    }

    fun invoke_metadata(): Boolean =
        resource?.isAlive == true && action?.callWith("MetadataInvoked") == true

    fun capture_typed(source: GodotObject): Boolean {
        release_typed()
        typed = source.getMetaSnapshot(this, StringName("typed")) as? FileDictionarySnapshot
        val root = typed ?: return false
        val child = (root[StringName("children")] as? List<*>)?.singleOrNull() as? FileDictionarySnapshot ?: return false
        val bytes = child[StringName("bytes")] as? PackedArray ?: return false
        val held = typedResource() ?: return false
        val fallback = source.getMetaSnapshot(this, StringName("missing"), mapOf(StringName("fallback") to 19L)) as? Map<*, *>
        return root.keyType == VariantType.STRING_NAME && child.keyType == VariantType.STRING_NAME &&
            child[StringName("resource")] === held && held.ownsReference &&
            bytes.variantType == VariantType.PACKED_BYTE_ARRAY && bytes == listOf(0L, 128L, 255L) &&
            root[StringName("count")] == 9_007_199_254_740_993L && fallback?.get(StringName("fallback")) == 19L
    }

    fun typed_old_refused(source: GodotObject, target: GodotObject): Boolean {
        val snapshot = typed ?: return false
        return runCatching { source.getOwnedMeta(this, StringName("typed")) }.isFailure &&
            runCatching { target.setMeta(StringName("typed"), snapshot) }.isFailure
    }

    fun replay_typed(target: GodotObject): Boolean {
        val snapshot = typed ?: return false
        target.setMetaSnapshot(StringName("typed"), snapshot)
        return true
    }

    fun reject_released_typed(target: GodotObject): Boolean {
        val snapshot = typed ?: return false
        val held = typedResource() ?: return false
        held.release()
        return !held.ownsReference && held.isAlive &&
            runCatching { target.setMetaSnapshot(StringName("typed"), snapshot) }.isFailure
    }

    fun clear_typed(target: GodotObject) {
        target.setMetaSnapshot(StringName("typed"), null)
    }

    fun release_typed() {
        typedResource()?.release()
        typed = null
    }

    private fun typedResource(): RefCounted? = typed?.get(StringName("resource")) as? RefCounted

    fun release_metadata(): Boolean {
        val droppedResource = resource?.release() == true
        val droppedAction = action?.release() == true
        resource = null
        action = null
        return droppedResource && droppedAction
    }
}
