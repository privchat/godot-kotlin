package godot.binding

import godot.scripting.GodotScript
import godot.scripting.RefCounted

/** One lease per distinct object during an owned Variant read, while Godot still holds its result. */
internal class FileSnapshotRefs(private val owner: GodotScript) {
    private val held = mutableMapOf<Long, RefCounted>()

    fun retain(id: Long): RefCounted = held.getOrPut(id) { RefCounted.wrap(id).retainFor(owner) }

    fun <T> decode(block: (FileSnapshotRefs) -> T): T = try {
        block(this)
    } catch (failure: Throwable) {
        held.values.forEach { it.release() }
        throw failure
    }
}
