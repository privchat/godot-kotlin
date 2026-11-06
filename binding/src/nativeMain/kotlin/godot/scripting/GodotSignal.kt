package godot.scripting

import godot.binding.CallableBridge
import godot.binding.NodeAccess
import godot.binding.signalArgumentAt

/**
 * Godot's `Signal` as a value — C#'s `Godot.Signal`, GDScript's `Signal`: an object and the name of a signal on it.
 *
 * (The name `Signal` is taken by the `@Signal` annotation that declares one.) It owns nothing and keeps nothing alive:
 * like a wrapper it carries an id, and every use asks the engine about that id afresh, so a signal whose object has
 * been freed answers [isNull] and refuses to [emit].
 */
class GodotSignal(val objectId: Long, val name: String) {
    /** True for an empty signal (no object) or one whose object is gone. */
    val isNull: Boolean get() = objectId == 0L || !NodeAccess.isAlive(objectId)

    /** The object the signal lives on, or null when it is gone. */
    val owner: GodotObject? get() = if (isNull) null else GodotObject.wrap(objectId)

    /** Emits it with [values] (each written by the same rules a `@Signal` emission's arguments are). */
    fun emit(vararg values: Any?) {
        check(!isNull) { "signal $name: its object is gone" }
        NodeAccess.emitSignal(objectId, name, values.mapIndexed { index, value -> signalArgumentAt(value, "signal $name", index) })
    }

    /**
     * Connects a closure owned by [owner]'s script instance — the same connection [Godot.connectArgs] makes, reached
     * from the value instead of the object. Answers the connection id for [Godot.disconnect].
     */
    fun connect(owner: GodotScript, handler: (SignalArgs) -> Unit): Long {
        check(!isNull) { "signal $name: its object is gone" }
        godot.binding.OwnedRefs.requireOwner(owner)
        return CallableBridge.connectArgs(objectId, name, owner.instanceId, handler)
    }

    override fun equals(other: Any?): Boolean = other is GodotSignal && other.objectId == objectId && other.name == name
    override fun hashCode(): Int = objectId.hashCode() * 31 + name.hashCode()
    override fun toString(): String = "$name@$objectId"

    companion object {
        /** The signal [name] on [target]. */
        fun of(target: GodotObject, name: String): GodotSignal = GodotSignal(target.instanceId, name)
    }
}
