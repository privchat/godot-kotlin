@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * Signal connections whose handler is a Kotlin closure (M2-C: capture, explicit disconnect, teardown).
 *
 * `callable_custom_create2` (gdextension_interface.h:2794-2805) builds an engine `Callable` out of three C
 * function pointers plus one `void *callable_userdata`; `Object.connect` then stores it in the signal's
 * connection list like any other callable. Everything below is bookkeeping around those two calls.
 *
 * **`callable_userdata` carries a connection id, not a pinned object.** `Long.toCPointer()`
 * ([kotlinx.cinterop Types.kt:204](file:///Users/brian/.konan/kotlin-native-prebuilt-macos-aarch64-2.4.20/sources) —
 * the same shape K/N's own `Worker.asCPointer` uses) hands the engine an integer wearing a pointer, which this
 * layer never dereferences: every callback looks the id up in [byId] first. A `StableRef` would be the other
 * obvious choice and the worse one, because the failure this file exists to survive is a callback that arrives
 * *after* its owner is gone. With a pinned reference that is a use-after-free whose outcome depends on somebody
 * remembering to dispose it; with an id it is a registry miss that answers "no such method" and counts itself.
 *
 * Lock discipline (§5ter) applies unchanged: the registry mutates under [BindingLock], and neither an engine call
 * nor user code ever runs under it — the engine reaches [callableCall] from `emit_signal` inside a frame, and the
 * handler may itself call the binding, which would nest a second acquisition on a non-recursive mutex.
 *
 * Ownership of the `Callable` itself: `callable_custom_create2` *constructs* one in [Connection.callable]
 * (`memnew(CallableCustomExtension)`, gdextension_interface.cpp:1617), and a `CallableCustom` is born with one
 * reference (callable.cpp:484-486) that its `Callable` holds. Every copy the engine makes takes another
 * (callable.cpp:424-436), and the `Callable` destructor gives one back — deleting the custom at zero, which is
 * what fires `free_func` (callable.cpp:438-445 with gdextension_interface.cpp:230-234). So [drop] gives back the
 * born reference and only *this* counter increments when the last reference — ours or the engine's — goes:
 * `conn_engine_freed` is the number of `Callable`s that actually died, which is why the acceptance can compare it
 * to `conn_created` and call a difference a leak.
 *
 * Three engine rules decide the shape of everything below, each read from the 4.8-beta2 source:
 * `Object::connect` rejects a callable whose `is_valid_func` answers false (object.cpp:1596), so a connection is
 * registered before it is offered; `Object::_predelete` frees the script instance (object.cpp:150) *before*
 * `~Object` walks the connection lists (object.cpp:2402 and :2419), so `siFree` is still in time to hand the engine
 * its own `disconnect` and the engine never sees a half-dropped slot; and `_emit_signal` skips a callable whose
 * `is_valid()` answers false without printing (object.cpp:1328), so a connection the engine cleaned up by itself
 * costs a silent miss rather than a call.
 */
internal object CallableBridge {
    /** `Object.connect(StringName signal, Callable callable, int flags = CONNECT_FLAGS_DEFAULT)`. */
    private const val CONNECT_HASH = 1518946055L
    private const val DISCONNECT_HASH = 1874754934L
    private const val IS_CONNECTED_HASH = 768136979L

    private class Connection(
        val id: Long,
        val targetId: Long,
        val signal: String,
        val ownerId: Long,
        val handler: (Long) -> Unit,
    ) {
        /** The heap slot holding our owned `Callable`; null once the reference has been given back. */
        var callable: CPointer<COpaquePointerVar>? = null
    }

    var created = 0L
        private set
    var opened = 0L
        private set
    var disconnected = 0L
        private set
    var droppedOnFree = 0L
        private set
    var refusedConnect = 0L
        private set
    var calls = 0L
        private set
    var refusedMiss = 0L
        private set
    var refusedDeadOwner = 0L
        private set
    var refusedArgument = 0L
        private set
    var engineFreed = 0L
        private set
    var bindFails = 0L
        private set

    private val byId = HashMap<Long, Connection>()
    private val byOwner = HashMap<Long, MutableList<Long>>()
    private var nextId = 1L

    /**
     * Connects [handler] to [signal] on the object [targetId], on behalf of the script instance [ownerId].
     * Answers the connection id, or -1 when the engine refused; a refusal leaves nothing registered.
     */
    fun connect(targetId: Long, signal: String, ownerId: Long, handler: (Long) -> Unit): Long {
        if (KotlinScriptType.instanceState(ownerId) == null) {
            report("connect refused: instance $ownerId has no live script")
            return -1
        }
        val id = withBindingLock { nextId++ }
        val connection = Connection(id, targetId, signal, ownerId, handler)
        val slot = createCallable(id, ownerId) ?: return fail(-1, "could not build a Callable for $signal")
        connection.callable = slot
        withBindingLock { created++ }
        // Registered *before* the engine call: `Object::connect` rejects a callable whose `is_valid_func` answers
        // false (object.cpp:1596), and that callback lands here — an unregistered id would refuse its own connection.
        withBindingLock {
            byId[id] = connection
            byOwner.getOrPut(ownerId) { mutableListOf() }.add(id)
        }
        if (!signalMethod("connect", CONNECT_HASH, connection)) {
            withBindingLock { detach(id); refusedConnect++ }
            drop(connection, disconnect = false)
            return fail(-1, "Godot refused to connect $signal")
        }
        withBindingLock { opened++ }
        return id
    }

    /** Gives the engine connection back and drops our reference to the Callable. False for an unknown id. */
    fun disconnect(id: Long): Boolean {
        val connection = withBindingLock { detach(id) } ?: return false
        // The engine's copy goes first: our destructor is only the *last* reference once the signal no longer
        // lists this connection, and `free_func` — which counts `engineFreed` — fires exactly then.
        signalMethod("disconnect", DISCONNECT_HASH, connection)
        drop(connection, disconnect = true)
        return true
    }

    /**
     * Runs the connection's handler through the same guarded entry the engine callback uses. This is the
     * deferred-callback test made reachable without a `Callable` crossing the boundary as an argument: a game
     * that stored the id and fires it later takes the identical lookup, liveness check and exception guard.
     */
    fun call(id: Long, value: Long): Boolean = dispatch(id, value)

    /** Whether the engine still lists this connection — its answer, not our registry's. */
    fun isConnected(id: Long): Boolean {
        val connection = withBindingLock { byId[id] } ?: return false
        return signalMethod("is_connected", IS_CONNECTED_HASH, connection)
    }

    /** Whether the id is still registered *and* both ends of the connection are alive. Used by `is_valid_func`. */
    fun isLive(id: Long): Boolean {
        val connection = withBindingLock { byId[id] } ?: return false
        return NodeAccess.isAlive(connection.targetId) &&
            KotlinScriptType.instanceState(connection.ownerId) != null
    }

    fun noteRefusedArgument() {
        withBindingLock { refusedArgument++ }
    }

    fun noteEngineFreed() {
        withBindingLock { engineFreed++ }
    }

    /**
     * Called from `siFree`: a script instance never outlives the connections it owns. The engine's own cleanup
     * runs later, in `~Object` (object.cpp:2419), so this is the point where the closure still has an owner to
     * hand its `Callable` back to.
     */
    fun releaseOwner(ownerId: Long): Long {
        val ids = withBindingLock { byOwner.remove(ownerId) ?: emptyList<Long>() }
        var released = 0L
        for (id in ids) {
            val connection = withBindingLock { byId.remove(id) } ?: continue
            signalMethod("disconnect", DISCONNECT_HASH, connection)
            // `disconnect = false`: this release is the `droppedOnFree` line of the ledger, not an explicit one.
            drop(connection, disconnect = false)
            withBindingLock { droppedOnFree++ }
            released++
        }
        return released
    }

    /**
     * The registry as one line, for `probeState`. The caller holds [BindingLock] (§5ter's contract).
     *
     * Three ledgers, each of which the acceptance closes independently: `open = disconnected + dropped_on_free`
     * says every connection ended one way or the other, `created = engine_freed` says every `Callable` the
     * extension built was released by the engine, and `live = 0` says nothing was left registered at exit.
     */
    fun stateUnderLock(): String =
        "conn_created=$created conn_open=$opened conn_disconnected=$disconnected " +
            "conn_dropped_on_free=$droppedOnFree conn_refused_connect=$refusedConnect " +
            "conn_live=${byId.size} conn_calls=$calls conn_miss=$refusedMiss " +
            "conn_dead_owner=$refusedDeadOwner conn_bad_arg=$refusedArgument conn_engine_freed=$engineFreed " +
            "conn_bind_fail=$bindFails"

    // --- internals ------------------------------------------------------------------------

    private fun fail(id: Long, message: String): Long {
        report(message)
        return id
    }

    private fun detach(id: Long): Connection? {
        val connection = byId.remove(id) ?: return null
        byOwner[connection.ownerId]?.let { peers ->
            peers.remove(id)
            if (peers.isEmpty()) byOwner.remove(connection.ownerId)
        }
        return connection
    }

    /** Gives back the reference `callable_custom_create2` handed us, then frees the slot it was built in. */
    private fun drop(connection: Connection, disconnect: Boolean) {
        val slot = connection.callable ?: return
        connection.callable = null
        Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE)?.invoke(slot)
        nativeHeap.free(slot)
        if (disconnect) withBindingLock { disconnected++ }
    }

    private fun createCallable(id: Long, ownerId: Long): CPointer<COpaquePointerVar>? {
        val create = Gd.callableCustomCreate2 ?: return null
        val slot = nativeHeap.alloc<COpaquePointerVar>()
        memScoped {
            val info = alloc<GDExtensionCallableCustomInfo2>()
            val tagged: COpaquePointer? = id.toCPointer()
            info.callable_userdata = tagged
            info.token = Gd.library
            info.object_id = ownerId.toULong()
            info.call_func = staticCFunction(::callableCall)
            info.is_valid_func = staticCFunction(::callableIsValid)
            info.free_func = staticCFunction(::callableFree)
            info.hash_func = null
            info.equal_func = null
            info.less_than_func = null
            info.to_string_func = null
            info.get_argument_count_func = null
            // "Provided struct can be safely freed once the function returns": the engine copies what it needs.
            create.invoke(slot.ptr, info.ptr)
        }
        return slot.ptr
    }

    /**
     * Calls `Object.connect`/`disconnect`/`is_connected` through the Variant path, with the signal name as a
     * String (the engine casts it to `StringName`) and our Callable as a CALLABLE Variant built from the slot.
     *
     * The Variant path rather than ptrcall because `connect`'s third argument has a default, and ptrcall reads
     * exactly `get_argument_count()` entries — the rule [NodeAccess] documents. For `is_connected` the answer is
     * the Variant the engine writes, so this reports true/false through the same call shape.
     */
    private fun signalMethod(method: String, hash: Long, connection: Connection): Boolean {
        val invoke = Gd.methodBindCall ?: return countBindFail()
        val target = NodeAccess.pointerOrNull(connection.targetId) ?: return false
        val bind = Gd.getMethodBind?.invoke(
            cachedStringName("Object").address, cachedStringName(method).address, hash,
        ) ?: return countBindFail()
        val slot = connection.callable ?: return false
        val toCallable = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE)
            ?: return countBindFail()
        return memScoped {
            val name = VariantSlot.uninitialized(this)
            if (!variantWriteString(name.pointer, connection.signal)) return false
            val callable = VariantSlot.uninitialized(this)
            toCallable.invoke(callable.pointer, slot)
            val result = VariantSlot.uninitialized(this)
            val error = alloc<GDExtensionCallError>()
            val args = allocArray<GDExtensionConstVariantPtrVar>(2)
            args[0] = name.pointer
            args[1] = callable.pointer
            try {
                invoke.invoke(bind, target, args, 2, result.pointer, error.ptr)
                if (error.error != GDEXTENSION_CALL_OK) false else when (method) {
                    // `connect` answers `Error` (OK = 0); `is_connected` answers a bool; `disconnect` answers
                    // nothing, so its slot keeps the NIL it was created with and reaching here is the whole answer.
                    "connect" -> variantReadInt(result.pointer) == 0L
                    "is_connected" -> variantReadInt(result.pointer) == 1L
                    else -> true
                }
            } finally {
                result.destroy()
                callable.destroy()
                name.destroy()
            }
        }
    }

    private fun countBindFail(): Boolean {
        withBindingLock { bindFails++ }
        return false
    }

    /**
     * The one guarded entry into a closure: registry lookup, liveness, argument check, then the user call.
     * Both callers reach it the same way — the engine through `call_func`, a test or game through [call] —
     * so a deferred callback that outlived its host fails here rather than in the handler.
     */
    fun dispatch(id: Long, value: Long): Boolean {
        val connection = withBindingLock {
            byId[id]?.also { calls++ }
        } ?: run {
            withBindingLock { refusedMiss++ }
            return false
        }
        if (KotlinScriptType.instanceState(connection.ownerId) == null) {
            withBindingLock { refusedDeadOwner++ }
            return false
        }
        // The last guard is the exception boundary: a closure that throws reaches a C function pointer, and an
        // exception unwinding out of one ends the process. §5quater's funnel is the same funnel here.
        return userBoundary("Callable.${connection.signal}", false) {
            connection.handler(value)
            true
        }
    }

}

// --- the three C function pointers handed to `callable_custom_create2` -------------------------------------
//
// `staticCFunction` only accepts an unbound, non-capturing function, so these live at file scope and reach the
// registry through [CallableBridge]'s few public entry points. That is also the honest shape: they are the engine's
// callbacks, not methods of the object that owns the connections.

private fun readId(userdata: COpaquePointer?): Long = userdata?.toLong() ?: -1L

@Suppress("unused")
private fun callableCall(
    userdata: COpaquePointer?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    returnSlot: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    // Written before anything else, including on the path that succeeds: `CallableCustomExtension::call`
    // declares its `GDExtensionCallError` uninitialised and copies all three fields out of it after calling us
    // (gdextension_interface.cpp:166-174), and nothing in the header says so. Measured, with the write missing, a
    // healthy `emit_signal` reported "Method expected 1 argument(s), but called with 1" — stack leftovers read
    // back as a call error. The script-instance channel does not have this trap; its error struct comes from a
    // constructed `Callable::CallError`, which is why `siCall` can leave it alone.
    error?.pointed?.apply {
        this.error = GDEXTENSION_CALL_OK
        argument = 0
        expected = 0
    }
    val id = readId(userdata)
    val value = if (argumentCount >= 1 && args != null) variantReadInt(args[0]) else null
    if (value == null) {
        CallableBridge.noteRefusedArgument()
        error?.pointed?.apply {
            this.error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            argument = 0
            expected = GDEXTENSION_VARIANT_TYPE_INT.toInt()
        }
        return
    }
    if (!CallableBridge.dispatch(id, value)) {
        error?.pointed?.apply {
            this.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            argument = -1
            expected = -1
        }
    }
    // `returnSlot` is left alone on purpose: the engine passes a live NIL Variant
    // (script_language_extension.h:950 with variant.h:168), and a Unit-returning handler has nothing to write.
}

/** The engine asks this before invoking, and drops the connection when it answers false. */
@Suppress("unused")
private fun callableIsValid(userdata: COpaquePointer?): GDExtensionBool =
    if (CallableBridge.isLive(readId(userdata))) 1.toUByte() else 0.toUByte()

/** Fires when the *last* reference to the `Callable` dies — ours, the engine's, whichever released it last. */
@Suppress("unused")
private fun callableFree(userdata: COpaquePointer?) = CallableBridge.noteEngineFreed()
