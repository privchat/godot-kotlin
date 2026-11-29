package godot.scripting

import godot.binding.CallableBridge
import godot.binding.signalArgumentAt

/** The engine's empty Callable Variant, as a distinct serialized value. */
object EmptyCallable

/**
 * Something callable across the engine boundary — the Kotlin side of Godot's `Callable`.
 *
 * A script meets this type in three places and each one decides what it may do with it:
 *  * **borrowed** — a `Callable` argument of a script method. It is the caller's Variant, read in place, and it
 *    stops existing when *that* method returns — not when an inner one does: a handler this callable runs can call
 *    back into Kotlin, and the borrow it read dies with its own frame while this one stays live. [call] on an
 *    expired wrapper answers false and counts `cb_stale`. This is the same borrow rule a `Node` argument follows,
 *    except that a node's identity outlives the call and a borrowed callable's does not.
 *  * **retained** — what [retainFor] answers: a copy of the caller's Variant, owned by the script instance that
 *    asked for it and released with it. A retained callable survives frames, which is what makes it storable in a
 *    field and fireable by a timer.
 *  * **a handout** — what [Godot.makeCallable] answers: one of this script's own closures, built as an engine
 *    `Callable` and handed to GDScript as a return value or a signal argument. GDScript may keep it, connect it
 *    elsewhere, or call it later; the closure stays owned by the script instance that made it.
 *
 * The three states are mutually exclusive and encoded as plain `Long`s, so a script field of this type carries no
 * engine pointer and survives a call boundary the way [Node.instanceId] does. [release] ends whichever state the
 * wrapper is in and answers false for a borrowed one, which has nothing to release.
 *
 * One `Long` is all [call] can carry, which is the shape a Kotlin-declared signal emits; [callWith] takes any
 * arity, including none, and is the way to call a GDScript `Callable` that expects something else.
 */
class Callable internal constructor(
    internal val handoutId: Long,
    internal val incomingId: Long,
    internal val retained: Boolean,
) {
    /** True for a callable this script built with [Godot.makeCallable]. */
    val isHandout: Boolean get() = handoutId != 0L

    /** True for a copy this script kept with [retainFor]. */
    val isRetained: Boolean get() = incomingId != 0L && retained

    /** True for an argument that is only alive inside the call that delivered it. */
    val isBorrowed: Boolean get() = incomingId != 0L && !retained

    /**
     * Whether calling it would reach something.
     *
     * For a handout this is this binding's own registration and its owner; for an incoming callable it is Godot's
     * answer, `Callable.is_valid()` — so a callable whose object was freed reads false without a Kotlin-side guess.
     */
    fun isValid(): Boolean =
        if (isHandout) CallableBridge.isLive(handoutId) else CallableBridge.isValidIncoming(incomingId)

    /** Matrix 2.14 (P5-76) — the method it names (`Callable.get_method`), or "" for a custom callable with none. */
    val methodName: String
        get() = when (val answer = CallableBridge.builtin(handoutId, incomingId, "get_method", emptyList())) {
            is godot.binding.SArg.Name -> answer.value
            is godot.binding.SArg.Text -> answer.value
            else -> ""
        }

    /** The arguments a call still takes (`get_argument_count`: bound arguments already subtracted), or -1. */
    val argumentCount: Long
        get() = (CallableBridge.builtin(handoutId, incomingId, "get_argument_count", emptyList()) as? godot.binding.SArg.Number)?.value ?: -1L

    /** The id of the object it calls into (`get_object_id`), or 0. */
    val objectId: Long
        get() = (CallableBridge.builtin(handoutId, incomingId, "get_object_id", emptyList()) as? godot.binding.SArg.Number)?.value ?: 0L

    /**
     * Queues a call for the end of the frame (`call_deferred`), each value written as [callWith] writes it. False when
     * the callable is gone or the engine refused to queue it.
     */
    fun callDeferred(vararg values: Any?): Boolean {
        val snapshots = values.mapIndexed { index, value -> signalArgumentAt(value, "callable deferred", index) }
        return CallableBridge.builtin(handoutId, incomingId, "call_deferred", snapshots) != null
    }

    /**
     * Matrix 2.14 (P5-77) — a new Callable with [values] bound after the caller's arguments (`Callable.bind`), kept
     * for [owner]'s script instance like [retainFor]'s copy: it survives frames, is released with that instance, and
     * [release] gives it back earlier.
     */
    fun bind(owner: GodotScript, vararg values: Any?): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val snapshots = values.mapIndexed { index, value -> signalArgumentAt(value, "callable bind", index) }
        val id = CallableBridge.builtinHeld(handoutId, incomingId, "bind", snapshots, owner.instanceId)
        if (id < 0) error("Callable could not be bound: it is gone or instance ${owner.instanceId} is not live")
        return ofRetained(id)
    }

    /** [bind]'s opposite (`Callable.unbind`): a new Callable that drops the last [count] arguments a caller passes. */
    fun unbind(owner: GodotScript, count: Int): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = CallableBridge.builtinHeld(handoutId, incomingId, "unbind", listOf(godot.binding.SArg.Number(count.toLong())), owner.instanceId)
        if (id < 0) error("Callable could not be unbound: it is gone or instance ${owner.instanceId} is not live")
        return ofRetained(id)
    }

    /**
     * Calls it with one argument. False means the callable is gone, was never valid, or the engine refused; a
     * refusal is counted (`cb_invoke_fail`, `cb_stale`) rather than thrown, so a deferred fire never aborts a frame.
     */
    fun call(value: Long): Boolean =
        if (isHandout) CallableBridge.call(handoutId, value) else CallableBridge.invoke(incomingId, value)

    /**
     * Calls it with an argument list of any arity — none included.
     *
     * For an incoming callable this is `Callable.call` through the engine's own `variant_call`, with each value
     * built into a Variant of its own and released when the call returns; for a handout it fires this script's own
     * closure through the same guarded entry the engine uses. A `List` becomes an engine `Array` and a `Map` a
     * `Dictionary`, element by element, so a nested container or an element with no spelling (a `Unit`, a raw
     * `Any`) raises and names its index — as does any other type this boundary cannot write. False answers mean the
     * callable is gone, expired, or the engine refused; counted as `cb_invoke_fail`/`cb_stale`, never thrown, so a
     * deferred fire cannot abort a frame.
     */
    fun callWith(vararg values: Any?): Boolean {
        val snapshots = values.mapIndexed { index, value ->
            signalArgumentAt(value, "callable ${if (isHandout) "handout $handoutId" else "incoming $incomingId"}", index)
        }
        return if (isHandout) CallableBridge.callValues(handoutId, snapshots)
        else CallableBridge.invokeValues(incomingId, snapshots)
    }

    /**
     * Calls through Godot and returns the successful Variant result. A successful NIL returns null.
     * Top-level RefCounted and Callable results are kept for [owner] and may be released early.
     * A stale callable, rejected call or unsupported value raises an error.
     */
    fun callResult(owner: GodotScript, vararg values: Any?): Any? {
        godot.binding.OwnedRefs.requireOwner(owner)
        check(isValid()) { "Callable.callResult failed: the callable is no longer valid" }
        val arguments = values.mapIndexed { index, value -> signalArgumentAt(value, "callable result", index) }
        return CallableBridge.invokeResult(owner, handoutId, incomingId, arguments)
    }

    /**
     * Keeps a borrowed argument past this call, on behalf of [owner] — the script instance that owns the field it
     * is about to be stored in. Fails with a Kotlin error for a handout (already kept) or a callable whose owner
     * is gone, which is the only way a `retainFor` on a stale wrapper can be reported honestly.
     */
    fun retainFor(owner: GodotScript): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        if (isHandout) error("a Callable made by this script is already kept; use release() to give it back")
        if (isRetained) error("this Callable is already retained")
        val id = CallableBridge.hold(incomingId, owner.instanceId)
        if (id < 0) error("Callable could not be retained: instance ${owner.instanceId} is not live or the argument is gone")
        return Callable.ofRetained(id)
    }

    /**
     * Gives this wrapper's hold back now. False for a borrowed wrapper — which has nothing to give — and for one
     * already released, so a double call is harmless.
     */
    fun release(): Boolean = when {
        isHandout -> CallableBridge.releaseHandout(handoutId)
        isRetained -> CallableBridge.releaseHeld(incomingId)
        else -> false
    }

    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (other !is Callable) return false
        // Godot compares two custom callables by `call_func` + `userdata`
        // (core/extension/gdextension_interface.cpp:65-73), i.e. by exactly these two numbers, so a Kotlin `==`
        // and a GDScript `callable == callable` agree on the one thing a script can observe.
        return handoutId == other.handoutId && incomingId == other.incomingId && retained == other.retained
    }

    override fun hashCode(): Int = (handoutId * 31L + incomingId + (if (retained) 7L else 0L)).toInt()

    override fun toString(): String = when {
        isHandout -> "Callable(handout=$handoutId)"
        isRetained -> "Callable(retained=$incomingId)"
        else -> "Callable(borrowed=$incomingId)"
    }

    internal companion object {
        fun ofHandout(id: Long): Callable = Callable(id, 0L, false)
        fun ofBorrow(id: Long): Callable = Callable(0L, id, false)
        fun ofRetained(id: Long): Callable = Callable(0L, id, true)
    }
}
