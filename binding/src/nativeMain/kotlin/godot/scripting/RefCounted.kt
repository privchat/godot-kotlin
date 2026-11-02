package godot.scripting

import godot.binding.NodeAccess
import godot.binding.OwnedRefs
import godot.binding.RefCountBridge

/**
 * An engine object whose lifetime is reference counted — `RefCounted` and everything under it, which in
 * practice means `Resource` (`LabelSettings`, `Gradient`, a saved `.tres`, …).
 *
 * A wrapper is in one of two states, and [ownsReference] says which:
 *  * **borrowed** — what a method argument or a returned object gives you. It carries an id and nothing else,
 *    so it cannot keep the object alive and dropping it releases nothing. Reading it after the object died
 *    raises "Godot object … is no longer alive", exactly like a [Node] wrapper.
 *  * **owning** — what [Godot.instantiateRef] or [retainFor] gives you: one reference on the engine object,
 *    registered against the script instance that asked for it.
 *
 * Every owning reference belongs to a script instance, because that is what makes forgetting `release()` a
 * wart rather than a leak: the reference comes back when that instance is freed with its owner. What the
 * runtime cannot do is break a *closed* cycle — two instances each owning a reference to the other, with
 * nothing outside holding either. Neither GDScript nor this language layer has a cycle collector for
 * `RefCounted` objects (the official Godot documentation states: "RefCounted instances caught in a cyclic
 * reference will not be freed automatically"); C# has a managed GC that eventually collects them. The rule
 * in this binding is to break the edge while one endpoint is still reachable ([release]), or to keep one
 * side borrowed.
 */
open class RefCounted : GodotScript() {
    /** True when this wrapper owes the engine one `unreference()`. */
    var ownsReference: Boolean = false
        internal set

    /** The instance whose death gives this wrapper's reference back; 0 while borrowed. */
    var referenceOwner: Long = 0L
        internal set

    /** False once the engine object is gone. A wrapper never keeps its object alive unless it owns a reference. */
    val isAlive: Boolean get() = NodeAccess.isAlive(instanceId)

    /** The engine class, e.g. `LabelSettings` — the answer Godot gives, not the declared Kotlin type. */
    val className: String get() = NodeAccess.classNameOf(instanceId)

    /**
     * The engine's own count for this object. Useful in a driver: `1` while only GDScript holds it, `2` once a
     * Kotlin instance owns a reference too.
     */
    val referenceCount: Long get() = NodeAccess.referenceCount(instanceId)

    /**
     * Takes one more reference for [owner] and answers a wrapper that owns it. This is how a borrowed object —
     * a method argument, a node's property — becomes something this script keeps.
     */
    fun retainFor(owner: GodotScript): RefCounted {
        check(owner.instanceId != 0L) {
            "retainFor requires a script instance mounted on an engine object; this one has instanceId=0"
        }
        check(NodeAccess.isAlive(owner.instanceId)) {
            "retainFor requires a live owner; instance ${owner.instanceId} is not alive"
        }
        val pointer = RefCountBridge.pointerOf(instanceId)
            ?: error("Godot object $instanceId is no longer alive")
        check(RefCountBridge.reference(pointer)) { "Godot object $instanceId could not be referenced" }
        OwnedRefs.register(owner.instanceId, instanceId)
        val owned = wrap(instanceId)
        owned.ownsReference = true
        owned.referenceOwner = owner.instanceId
        return owned
    }

    /**
     * Gives this wrapper's reference back now, which is how a cycle gets broken deliberately. Answers false for
     * a borrowed wrapper or one already released, so a double call is harmless. True with the second answer
     * meaning the engine object died right here.
     */
    fun release(): Boolean {
        if (!ownsReference) return false
        ownsReference = false
        val owner = referenceOwner
        referenceOwner = 0L
        // Unregister first. If it returns false, the reference was already released by `releaseAll()`
        // (called from `siFree` when the owner was freed), so we must not call `unreference()` again —
        // that would decrement the engine's count a second time and could destroy the object prematurely.
        val stillRegistered = owner != 0L && OwnedRefs.unregister(owner, instanceId)
        if (!stillRegistered) return false
        val pointer = RefCountBridge.pointerOf(instanceId) ?: return false
        return RefCountBridge.release(pointer)
    }

    internal companion object {
        /** A borrowed wrapper for an object id — the shape every read channel hands out. */
        fun wrap(id: Long): RefCounted = RefCounted().also { it.instanceId = id }
    }
}
