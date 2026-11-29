package test.project

import godot.api.getMeta
import godot.scripting.Callable
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.RefCounted
import godot.scripting.StringName

class KotlinOwnedMetadata : Node() {
    private var resource: RefCounted? = null
    private var action: Callable? = null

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

    fun release_metadata(): Boolean {
        val droppedResource = resource?.release() == true
        val droppedAction = action?.release() == true
        resource = null
        action = null
        return droppedResource && droppedAction
    }
}
