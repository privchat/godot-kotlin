package godot.scripting

import godot.binding.EngineCall
import godot.binding.SArg
import godot.binding.serializedVariantSArg

/**
 * Copies a metadata Variant with its supported packed and typed dictionary shapes intact.
 * Nested RefCounted values are retained for [owner] until released or the script instance ends.
 */
fun GodotObject.getMetaSnapshot(owner: GodotScript, name: StringName, default: Any? = null): Any? =
    EngineCall.ownedVariant(owner, instanceId, "Object", "get_meta", 3990617847L, 2,
        SArg.Name(name.text), serializedVariantSArg(default), preservePacked = true)

/** Writes a complete metadata Variant, or removes the entry for null. Invalid input leaves the entry unchanged. */
fun GodotObject.setMetaSnapshot(name: StringName, value: Any?) {
    EngineCall.void(instanceId, "Object", "set_meta", 3776071444L, 2,
        SArg.Name(name.text), serializedVariantSArg(value))
}
