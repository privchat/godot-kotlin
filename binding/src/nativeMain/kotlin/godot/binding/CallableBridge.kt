@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.api.GodotError
import godot.api.Thread
import godot.gdext.*
import godot.scripting.EditorObjectMenuContext
import godot.scripting.EditorPathMenuContext
import godot.scripting.FileSystemMenuContext
import godot.scripting.GodotScript
import godot.scripting.SceneTreeMenuContext
import godot.scripting.ScriptCodeMenuContext
import godot.scripting.SignalArgs
import kotlinx.cinterop.*

internal enum class EditorMenuType { FILE_SYSTEM, SCENE_TREE, SCRIPT_CODE, PATH, OBJECT }

internal typealias ExportResultCallback =
    (CPointer<GDExtensionConstVariantPtrVar>?, Long) -> GodotError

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
 *
 * ## The boundary type `Callable` — two more shapes, same registry
 *
 *  * A **handout** is one of our closures with no signal behind it: [Connection.targetId] is 0, there is no
 *    `Object.connect`, and nothing about [callableCall], [callableIsValid] or [dispatch] changes. `variant_get_ptr_from_type_constructor(CALLABLE)`
 *    is `VariantTypeConstructor<Callable>::variant_from_type` = `memnew_placement(r_variant, Variant(*(Callable *)p_value))`
 *    ([core/variant/variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)),
 *    i.e. the engine's own `Variant(const Callable &)`, which copies and therefore *takes a reference* to the
 *    custom. GDScript can then store it in a variable, connect it to a different node's signal, and call it
 *    frames later — every one of those re-enters this file through [callableCall].
 *  * An **incoming** callable is the engine's, never ours: a CALLABLE argument. During the call this binding
 *    borrows the argument Variant and invokes it with `variant_call(self, "call", …)`, the same builtin-method
 *    route [godot.binding.GodotContainers] uses for `array.append`. [hold] copies that argument into a
 *    `VariantSlot.permanent()` so a script can fire it after the frame ends; the copy belongs to the script
 *    instance and goes with it in `siFree`.
 *
 * Borrowed wrappers expire on purpose, and only with the call that delivered them. A borrow is a raw pointer into
 * one call's argument array, so [endCall] — which `siCall` runs after its dispatch branches — drops the borrows
 * *that frame read*. A nested dispatch (a callable argument whose own call re-enters a Kotlin method) therefore
 * expires its own borrows and leaves the outer frame's alone; a script that kept a wrapper past its own call gets
 * `cb_stale`, not a read of the caller's stack.
 *
 * ## The typed argument channel: what reaches a handler, and who checks it
 *
 * A connection names its signal with a **string**, so on this side there is no `@Signal` declaration to consult —
 * the emitting half checks arity at the declaration, the receiving half can only check at the *getter the handler
 * asks for*. That is the split this file keeps: [callableCall] reads the engine's array into a `List<SArg>` snapshot
 * ([readSignalArguments], one Variant per argument, object arguments carrying ids and never pointers) and hands the
 * handler a [SignalArgs] over it. Nothing here polices the arity — an emission of the wrong shape for the handler is
 * answered by `signal argument 0 is ARRAY, not INT` from the getter, counted as `sig_arg_refused` and, if the handler
 * lets it escape, stopped at the exception boundary like any other Kotlin failure. The snapshot is what makes a
 * stored argument safe: the engine's array belongs to the emitting frame and is gone when the handler returns.
 *
 * The legacy gate stays because it is a measured behaviour, not decoration: `(Long) -> Unit` connections — the only
 * shape before this channel existed — take one engine INT or a counted `conn_bad_arg` refusal *in front of* the
 * handler, which is what `closure_probe` case G1 asserts. A legacy connection therefore reads no `sig_reads` at all.
 */
internal object CallableBridge {
    /** `Object.connect(StringName signal, Callable callable, int flags = CONNECT_FLAGS_DEFAULT)`. */
    private const val CONNECT_HASH = 1518946055L
    private const val DISCONNECT_HASH = 1874754934L
    private const val IS_CONNECTED_HASH = 768136979L

    /**
     * Two words — 16 bytes — is the whole of an engine `Callable`:
     * `alignas(8) StringName method; union { uint64_t object; CallableCustom *custom; }`
     * ([core/variant/callable.h:46-53](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.h#L46),
     * where the comment above it reads "Enforce 16 bytes with `alignas`"). `callable_custom_create2`
     * placement-constructs exactly that at the address it is handed
     * ([core/extension/gdextension_interface.cpp:1617-1619](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1617)).
     */
    private const val CALLABLE_WORDS = 2

    private class Connection(
        val id: Long,
        /** 0 for a handout: no `Object`, so no `connect`/`disconnect` and nothing in a signal list. */
        val targetId: Long,
        val signal: String,
        val ownerId: Long,
        val handler: ((SignalArgs) -> Unit)?,
        /**
         * Whether this is a `(Long) -> Unit` connection from before the typed argument channel existed. It is not
         * decoration: [callableCall] keeps the old arity gate for these — one engine `INT` or a counted refusal —
         * because that gate is what `closure_probe` case G1 measures, and a legacy handler that read `args.long(0)`
         * on a zero-argument emission would raise inside the boundary instead of answering the engine an
         * `INVALID_ARGUMENT`.
         */
        val legacy: Boolean,
        val fileSystemMenuHandler: ((FileSystemMenuContext) -> Unit)? = null,
        val sceneTreeMenuHandler: ((SceneTreeMenuContext) -> Unit)? = null,
        val scriptCodeMenuHandler: ((ScriptCodeMenuContext) -> Unit)? = null,
        val editorPathMenuHandler: ((EditorPathMenuContext) -> Unit)? = null,
        val editorObjectMenuHandler: ((EditorObjectMenuContext) -> Unit)? = null,
        val editorOwned: Boolean = false,
        val exportResultHandler: ExportResultCallback? = null,
        val methodArity: Int? = null,
    ) {
        /** The heap slot holding our owned `Callable`; null once the reference has been given back. */
        var callable: CPointer<COpaquePointerVar>? = null
    }

    /**
     * An incoming CALLABLE argument: [source] borrowed for the length of the call, or [slot] kept past it. P5-95 — a
     * [frameCopy] is a container element's copy: it lives in [slot] (the element's own Variant dies with the walk that
     * read it) but expires with its frame exactly like a borrow, and [endCall] destroys the copy.
     */
    private class Incoming(
        val id: Long,
        val ownerId: Long,
        val slot: VariantSlot?,
        val source: COpaquePointer?,
        val frameCopy: Boolean = false,
    )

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
    /** Custom callables built for GDScript to hold, as a breakdown of [created]. */
    var handouts = 0L
        private set
    var handoutDrops = 0L
        private set
    /** A `callable_custom_create2` slot that did not come back holding a `CallableCustom` pointer. */
    var slotBad = 0L
        private set
    var held = 0L
        private set
    var heldReleased = 0L
        private set
    var holdFails = 0L
        private set
    var borrowed = 0L
        private set
    var invokes = 0L
        private set
    var invokeFails = 0L
        private set
    /** Attempts to use a wrapper whose call had already ended, or whose instance had already died. */
    var stale = 0L
        private set

    private val byId = HashMap<Long, Connection>()
    private val byOwner = HashMap<Long, MutableList<Long>>()
    private val incoming = HashMap<Long, Incoming>()
    private val incomingByOwner = HashMap<Long, MutableList<Long>>()
    private var nextId = 1L

    /**
     * Connects a one-`Long` [handler] to [signal] on the object [targetId], on behalf of the script instance
     * [ownerId]. Answers the connection id, or -1 when the engine refused; a refusal leaves nothing registered.
     */
    fun connect(targetId: Long, signal: String, ownerId: Long, handler: (Long) -> Unit): Long =
        connectAt(targetId, signal, ownerId, { args -> handler(args.long(0)) }, legacy = true)

    /**
     * [connect] for a handler that reads the emission itself — zero arguments, several, objects. The connection is
     * registered the same way and ends the same way; only the argument channel differs.
     */
    fun connectArgs(targetId: Long, signal: String, ownerId: Long, handler: (SignalArgs) -> Unit): Long =
        connectAt(targetId, signal, ownerId, handler, legacy = false)

    /** The completion coordinator owns this connection and disconnects it when the active CodeEdit changes. */
    fun connectEditorLookup(editorId: Long, handler: (SignalArgs) -> Unit): Long =
        connectAt(editorId, "symbol_lookup", editorId, handler, legacy = false, editorOwned = true)

    fun connectHelperCompletion(editorId: Long, handler: () -> Unit): Long =
        connectAt(editorId, "code_completion_requested", editorId, { handler() }, legacy = false, editorOwned = true)

    fun connectEditorHover(editorId: Long, handler: (SignalArgs) -> Unit): Long =
        connectAt(editorId, "symbol_hovered", editorId, handler, legacy = false, editorOwned = true)

    /** The callback belongs to the filesystem signal emitter. The coordinator scopes it to the active editor. */
    fun connectEditorFilesystemChanged(filesystemId: Long, handler: () -> Unit): Long =
        connectAt(filesystemId, "filesystem_changed", filesystemId, { handler() }, legacy = false, editorOwned = true)

    private fun connectAt(
        targetId: Long,
        signal: String,
        ownerId: Long,
        handler: (SignalArgs) -> Unit,
        legacy: Boolean,
        editorOwned: Boolean = false,
    ): Long {
        if (!editorOwned && KotlinScriptType.instanceState(ownerId) == null) {
            report("connect refused: instance $ownerId has no live script")
            return -1
        }
        val id = withBindingLock { nextId++ }
        val connection = Connection(id, targetId, signal, ownerId, handler, legacy, editorOwned = editorOwned)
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
        if (connection.targetId == 0L) {
            // A handout is not in any signal list; dropping our born reference is the whole of ending it.
            drop(connection, disconnect = false)
            withBindingLock { handoutDrops++ }
            return true
        }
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

    /** [call] with an emission-shaped argument list, for a connection made by [connectArgs]. */
    fun callValues(id: Long, values: List<SArg>): Boolean = dispatchValues(id, values)

    /** Whether [id] is a legacy one-`Long` connection, which is the only shape [callableCall] gates on arity. */
    fun methodArity(id: Long): Int? = withBindingLock { byId[id]?.methodArity }

    fun isLegacy(id: Long): Boolean = withBindingLock { byId[id]?.legacy == true }

    fun editorMenuType(id: Long): EditorMenuType? = withBindingLock {
        val connection = byId[id] ?: return@withBindingLock null
        when {
            connection.fileSystemMenuHandler != null -> EditorMenuType.FILE_SYSTEM
            connection.sceneTreeMenuHandler != null -> EditorMenuType.SCENE_TREE
            connection.scriptCodeMenuHandler != null -> EditorMenuType.SCRIPT_CODE
            connection.editorPathMenuHandler != null -> EditorMenuType.PATH
            connection.editorObjectMenuHandler != null -> EditorMenuType.OBJECT
            else -> null
        }
    }

    /** Whether the engine still lists this connection — its answer, not our registry's. */
    fun isConnected(id: Long): Boolean {
        val connection = withBindingLock { byId[id] } ?: return false
        return signalMethod("is_connected", IS_CONNECTED_HASH, connection)
    }

    /** Whether the id is still registered *and* both ends of the connection are alive. Used by `is_valid_func`. */
    fun isLive(id: Long): Boolean {
        val connection = withBindingLock { byId[id] } ?: return false
        // A handout has no Object end; its liveness is its owner's, which is also what the engine's
        // `Callable::is_valid()` asks us for (gdextension_interface.cpp:132-136).
        if (connection.targetId != 0L && !NodeAccess.isAlive(connection.targetId)) return false
        return connection.editorOwned || KotlinScriptType.instanceState(connection.ownerId) != null
    }

    /**
     * Builds a callable GDScript can hold: our [handler], no signal behind it, belonging to instance [ownerId].
     * Answers the handout id, or -1 when the owner is gone or the engine could not build the `Callable`.
     *
     * Unlike [connect] there is no engine object to refuse it, so registration is the whole of creation, and the
     * born reference stays ours until [releaseHandout] or the owner's death.
     */
    fun makeHandout(ownerId: Long, label: String, handler: (Long) -> Unit): Long =
        handoutAt(ownerId, label, { args -> handler(args.long(0)) }, legacy = true)

    /** [makeHandout] for a closure that takes the whole emission — what GDScript calls a zero- or multi-argument callable. */
    fun makeHandoutArgs(ownerId: Long, label: String, handler: (SignalArgs) -> Unit): Long =
        handoutAt(ownerId, label, handler, legacy = false)

    fun makeMethodHandout(ownerId: Long, label: String, arity: Int, handler: (SignalArgs) -> Unit): Long {
        require(arity == 0 || arity == 1)
        return handoutAt(ownerId, label, handler, legacy = arity == 1, methodArity = arity)
    }

    fun makeFileSystemMenuHandout(ownerId: Long, label: String, handler: (FileSystemMenuContext) -> Unit): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, fileSystemMenuHandler = handler)

    fun makeSceneTreeMenuHandout(ownerId: Long, label: String, handler: (SceneTreeMenuContext) -> Unit): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, sceneTreeMenuHandler = handler)

    fun makeScriptCodeMenuHandout(ownerId: Long, label: String, handler: (ScriptCodeMenuContext) -> Unit): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, scriptCodeMenuHandler = handler)

    fun makeEditorPathMenuHandout(ownerId: Long, label: String, handler: (EditorPathMenuContext) -> Unit): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, editorPathMenuHandler = handler)

    fun makeEditorObjectMenuHandout(ownerId: Long, label: String, handler: (EditorObjectMenuContext) -> Unit): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, editorObjectMenuHandler = handler)

    fun makeExportResultHandout(ownerId: Long, label: String, handler: ExportResultCallback): Long =
        handoutAt(ownerId, label, handler = null, legacy = false, exportResultHandler = handler)

    private fun handoutAt(
        ownerId: Long,
        label: String,
        handler: ((SignalArgs) -> Unit)?,
        legacy: Boolean,
        fileSystemMenuHandler: ((FileSystemMenuContext) -> Unit)? = null,
        sceneTreeMenuHandler: ((SceneTreeMenuContext) -> Unit)? = null,
        scriptCodeMenuHandler: ((ScriptCodeMenuContext) -> Unit)? = null,
        editorPathMenuHandler: ((EditorPathMenuContext) -> Unit)? = null,
        editorObjectMenuHandler: ((EditorObjectMenuContext) -> Unit)? = null,
        exportResultHandler: ExportResultCallback? = null,
        methodArity: Int? = null,
    ): Long {
        if (KotlinScriptType.instanceState(ownerId) == null) {
            report("makeCallable refused: instance $ownerId has no live script")
            return -1
        }
        val id = withBindingLock { nextId++ }
        val connection = Connection(id, 0L, label, ownerId, handler, legacy, fileSystemMenuHandler, sceneTreeMenuHandler,
            scriptCodeMenuHandler, editorPathMenuHandler, editorObjectMenuHandler, exportResultHandler = exportResultHandler,
            methodArity = methodArity)
        val slot = createCallable(id, ownerId, exportResultHandler != null, methodArity)
            ?: return fail(-1, "could not build a Callable for $label")
        connection.callable = slot
        withBindingLock {
            created++
            handouts++
            byId[id] = connection
            byOwner.getOrPut(ownerId) { mutableListOf() }.add(id)
        }
        return id
    }

    /** The live `Callable` address of a handout, for the return-value write. Null when the id is not registered. */
    fun handoutSource(id: Long): CPointer<COpaquePointerVar>? = withBindingLock {
        val connection = byId[id] ?: return@withBindingLock null
        if (connection.targetId != 0L) null else connection.callable
    }

    /** Gives back our born reference and unregisters. False for an unknown id; the engine's copies are unaffected. */
    fun releaseHandout(id: Long): Boolean {
        val connection = withBindingLock { detach(id) } ?: return false
        drop(connection, disconnect = false)
        withBindingLock { handoutDrops++ }
        return true
    }

    /**
     * Registers a CALLABLE argument for the length of this call. The returned id is a *pointer ticket*: it says
     * nothing about the engine object behind it, and [endCall] invalidates it.
     */
    fun borrowArgument(source: GDExtensionConstVariantPtr?): Long {
        if (source == null) return -1
        val id = withBindingLock { nextId++ }
        withBindingLock {
            incoming[id] = Incoming(id, 0L, null, source)
            borrowed++
        }
        return id
    }

    /**
     * P5-95 — a CALLABLE *element* of a `List<Callable>`/`Map<String, Callable>` argument: copied, because the walk's
     * element slot is reused for the next element, and registered as a borrow of the current frame — the script sees a
     * borrowed [godot.scripting.Callable] that expires when the call ends, and `retainFor` keeps it past that.
     */
    fun borrowCopy(source: GDExtensionConstVariantPtr?): Long {
        if (source == null) return -1
        val slot = VariantSlot.permanent()
        if (!variantCopyInto(slot, source)) {
            slot.destroy()
            return -1
        }
        val id = withBindingLock { nextId++ }
        withBindingLock {
            incoming[id] = Incoming(id, 0L, slot, null, frameCopy = true)
            borrowed++
            elementCopies++
        }
        return id
    }

    /** P5-95 — element copies made by [borrowCopy], and those [endCall] destroyed; the two balance at every frame end. */
    var elementCopies = 0L
        private set
    var elementCopyDrops = 0L
        private set

    /** Debugger metadata uses registration only, without retaining or reading the native Variant. */
    fun isIncomingRegistered(id: Long): Boolean = withBindingLock { incoming.containsKey(id) }

    /** The Variant address an incoming id points at, or null once it has expired. */
    fun incomingSource(id: Long): COpaquePointer? = withBindingLock {
        val entry = incoming[id] ?: return@withBindingLock null
        entry.slot?.pointer ?: entry.source
    }

    /**
     * Copies an incoming callable so it outlives the call, and registers the copy against [ownerId]. Answers the
     * new id, or -1 — [godot.scripting.Callable.retainFor] turns that into an error for the script to see.
     */
    fun hold(id: Long, ownerId: Long): Long {
        val source = withBindingLock { incoming[id]?.let { it.slot?.pointer ?: it.source } }
        if (source == null || KotlinScriptType.instanceState(ownerId) == null) {
            withBindingLock { holdFails++ }
            return -1
        }
        val slot = VariantSlot.permanent()
        if (!variantCopyInto(slot, source)) {
            slot.destroy()
            withBindingLock { holdFails++ }
            return -1
        }
        val heldId = withBindingLock { nextId++ }
        withBindingLock {
            incoming[heldId] = Incoming(heldId, ownerId, slot, null)
            incomingByOwner.getOrPut(ownerId) { mutableListOf() }.add(heldId)
            held++
        }
        return heldId
    }

    /** [hold] for a Callable Variant this binding has in hand (a builtin's answer) rather than an incoming argument. */
    fun holdVariant(source: GDExtensionConstVariantPtr, ownerId: Long): Long {
        if (KotlinScriptType.instanceState(ownerId) == null) {
            withBindingLock { holdFails++ }
            return -1
        }
        val slot = VariantSlot.permanent()
        if (!variantCopyInto(slot, source)) {
            slot.destroy()
            withBindingLock { holdFails++ }
            return -1
        }
        val heldId = withBindingLock { nextId++ }
        withBindingLock {
            incoming[heldId] = Incoming(heldId, ownerId, slot, null)
            incomingByOwner.getOrPut(ownerId) { mutableListOf() }.add(heldId)
            held++
        }
        return heldId
    }

    /**
     * P5-92 — writes [value] into an uninitialised Variant slot as the CALLABLE it stands for: a handout as the
     * Callable this binding built, a retained or borrowed one as a copy of the Variant it holds. False when it is gone.
     */
    fun writeVariant(dest: GDExtensionVariantPtr, value: godot.scripting.Callable): Boolean {
        if (value.isHandout) {
            val slot = handoutSource(value.handoutId) ?: return false
            val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE) ?: return false
            toVariant.invoke(dest, slot)
            return true
        }
        val source = incomingSource(value.incomingId) ?: return false
        val copy = Gd.variantNewCopy ?: return false
        copy.invoke(dest, source)
        return true
    }

    /**
     * P5-92 — what an exported `Callable?` property's write does with an incoming value: copy it into a slot owned by
     * [ownerId], then release the retained copy the property held before ([previous]). The property owns the
     * retained copy in its field — whether the engine's `set` or the script put it there — exactly as a GDScript
     * variable owns its Callable; a handout is not released (it belongs to the closure it fires). Answers the new
     * value, or null for an empty one; a refusal is `Result.failure`, which leaves the field untouched.
     */
    fun exportAssign(source: GDExtensionConstVariantPtr?, ownerId: Long, previous: godot.scripting.Callable?): Result<godot.scripting.Callable?> {
        var next: godot.scripting.Callable? = null
        if (source != null) {
            val id = holdVariant(source, ownerId)
            if (id < 0) return Result.failure(IllegalStateException("Callable export could not be kept for instance $ownerId"))
            next = godot.scripting.Callable.ofRetained(id)
        }
        if (previous != null && previous.isRetained) previous.release()
        return Result.success(next)
    }

    /**
     * P5-96 — [exportAssign] for a `List<Callable>`/`Map<String, Callable>` export: every incoming element (a borrowed
     * copy) is retained for [ownerId], then the retained elements of [previous] are released. All or nothing — if one
     * element cannot be kept, the ones kept so far are released and the field keeps its value.
     */
    fun exportAssignAll(incoming: Collection<godot.scripting.Callable>, ownerId: Long, previous: Collection<godot.scripting.Callable>): Result<List<godot.scripting.Callable>> {
        val kept = ArrayList<godot.scripting.Callable>(incoming.size)
        for (element in incoming) {
            val id = if (element.isHandout) -1L else hold(element.incomingId, ownerId)
            if (id < 0) {
                kept.forEach { it.release() }
                return Result.failure(IllegalStateException("Callable export element could not be kept for instance $ownerId"))
            }
            kept.add(godot.scripting.Callable.ofRetained(id))
        }
        previous.forEach { if (it.isRetained) it.release() }
        return Result.success(kept)
    }

    /** Gives back one retained copy. False when the id is unknown or already released. */
    fun releaseHeld(id: Long): Boolean {
        val entry = withBindingLock { detachIncoming(id) } ?: return false
        if (entry.slot == null) return false
        entry.slot.destroy()
        withBindingLock { heldReleased++ }
        return true
    }

    /**
     * Calls a callable this binding is holding — retained, or borrowed inside the current call — through the
     * engine's own `Callable.call` builtin method. A handout id does not come here: firing our own closure goes
     * through [dispatch], which is the path the engine itself takes.
     */
    fun invoke(id: Long, value: Long): Boolean = invokeValues(id, listOf(SArg.Number(value)))

    /**
     * [invoke] with an argument list of any arity. Each value is built into a Variant of its own before the call
     * and destroyed after it, exactly as [NodeAccess.emitSignal] does — `variant_call` takes a `const Variant **`
     * the callee reads synchronously, so nothing here has to outlive the call.
     */
    fun invokeValues(id: Long, values: List<SArg>): Boolean = memScoped {
        val source = incomingSource(id)
        if (source == null) {
            withBindingLock { stale++ }
            return false
        }
        val call = Gd.variantCall ?: run {
            withBindingLock { bindFails++ }
            return false
        }
        val method = cachedStringName("call")
        val arguments = ArrayList<VariantSlot>(values.size)
        try {
            for (value in values) {
                val slot = value.build(this) ?: run {
                    // The `finally` below releases what was built so far; this argument never got a slot.
                    withBindingLock { invokeFails++ }
                    return@memScoped false
                }
                arguments.add(slot)
            }
            val args = allocArray<GDExtensionConstVariantPtrVar>(values.size)
            for (index in arguments.indices) args[index.toLong()] = arguments[index].pointer
            val result = VariantSlot.uninitialized(this)
            val error = alloc<GDExtensionCallError>()
            // Written first, exactly as [callableCall] does: `variant_call` only fills the struct on the paths it
            // knows about, and a stack leftover read back as "OK" would make a failure look like a success.
            error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            call.invoke(source, method.address, args, values.size.toLong(), result.pointer, error.ptr)
            result.destroy()
            if (error.error != GDEXTENSION_CALL_OK) {
                withBindingLock { invokeFails++ }
                false
            } else {
                withBindingLock { invokes++ }
                true
            }
        } finally {
            for (slot in arguments) slot.destroy()
        }
    }

    /** The engine's own `Callable.is_valid()` for an incoming id; false for a stale or unknown one. */
    /**
     * Matrix 2.14 (P5-76) — a builtin method of the callable's engine Variant (`get_method`, `get_argument_count`,
     * `get_object_id`, `call_deferred`, …), its answer read back as a snapshot. A handout's storage is a raw Callable,
     * so it is wrapped in a Variant for the call; an incoming one already is one. Null when the callable is gone or the
     * engine refused the call.
     */
    fun builtin(handoutId: Long, incomingId: Long, method: String, values: List<SArg>): SArg? =
        withBuiltinResult(handoutId, incomingId, method, values) { result -> readSignalArgument(result, ArrayList()) }

    /**
     * Matrix 2.14 (P5-77) — a builtin that answers a new Callable (`bind`, `unbind`), kept for [ownerId] the way
     * [hold] keeps a retained argument: the answer is copied into a permanent slot before the call's result dies.
     * Answers the held id, or -1.
     */
    fun builtinHeld(handoutId: Long, incomingId: Long, method: String, values: List<SArg>, ownerId: Long): Long =
        withBuiltinResult(handoutId, incomingId, method, values) { result ->
            if (variantTypeOf(result) == GDEXTENSION_VARIANT_TYPE_CALLABLE) holdVariant(result, ownerId) else -1L
        } ?: -1L

    /** Suspends no engine references past this call except the explicit ownership ticket in a returned value. */
    fun invokeResult(owner: GodotScript, handoutId: Long, incomingId: Long, values: List<SArg>): Any? {
        var answer: Any? = null
        val received = withBuiltinResult(handoutId, incomingId, "call", values) { slot ->
            val borrows = ArrayList<Long>()
            try {
                answer = ContainerNesting.allowing(fileKeys = true) {
                    val read = readSignalArgument(slot, borrows)
                    EngineCall.retainVariantAnswer(owner, read, preservePacked = true) { "Callable.callResult" }
                }
            } finally {
                if (borrows.isNotEmpty()) endCall(borrows)
            }
            true
        }
        check(received == true) { "Callable.callResult failed: the engine rejected the call" }
        return answer
    }

    private fun <T> withBuiltinResult(
        handoutId: Long,
        incomingId: Long,
        method: String,
        values: List<SArg>,
        read: (GDExtensionConstVariantPtr) -> T,
    ): T? = memScoped {
        val call = Gd.variantCall ?: return@memScoped null
        var wrapper: VariantSlot? = null
        val self: COpaquePointer = if (handoutId != 0L) {
            val source = handoutSource(handoutId) ?: return@memScoped null
            val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE) ?: return@memScoped null
            val slot = VariantSlot.uninitialized(this)
            toVariant.invoke(slot.pointer, source)
            wrapper = slot
            slot.pointer
        } else incomingSource(incomingId) ?: return@memScoped null
        val built = ArrayList<VariantSlot>(values.size)
        try {
            for (value in values) built.add(value.build(this) ?: return@memScoped null)
            val args = allocArray<GDExtensionConstVariantPtrVar>(values.size.coerceAtLeast(1))
            for (index in built.indices) args[index.toLong()] = built[index].pointer
            val result = VariantSlot.uninitialized(this)
            val error = alloc<GDExtensionCallError>()
            error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            call.invoke(self.reinterpret(), cachedStringName(method).address, args, values.size.toLong(), result.pointer, error.ptr)
            try {
                if (error.error == GDEXTENSION_CALL_OK) read(result.pointer) else null
            } finally {
                result.destroy()
            }
        } finally {
            built.forEach { it.destroy() }
            wrapper?.destroy()
        }
    }

    fun isValidIncoming(id: Long): Boolean {
        val source = incomingSource(id) ?: return false
        val call = Gd.variantCall ?: run {
            withBindingLock { bindFails++ }
            return false
        }
        val method = cachedStringName("is_valid")
        return memScoped {
            val result = VariantSlot.uninitialized(this)
            val error = alloc<GDExtensionCallError>()
            error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            call.invoke(source, method.address, null, 0, result.pointer, error.ptr)
            // `is_valid` answers a BOOL Variant and `variantReadInt` reads it the same way `is_connected` is read
            // in [signalMethod]; a null read means the engine did not answer, which is false, not "non-zero".
            val answer = if (error.error != GDEXTENSION_CALL_OK) false else variantReadInt(result.pointer).let { it != null && it != 0L }
            result.destroy()
            answer
        }
    }

    /**
     * Ends one dispatched call: the borrows *that frame* read are invalid from here on, because their Variants
     * belong to its argument array. Held copies are not touched, and neither is a borrow belonging to a call still
     * on the stack — [ScriptCallFrame] hands in the ids it read, so a nested call expires its own and leaves the
     * outer frame's callable. `siCall` calls this after its dispatch branches, on every path.
     */
    fun endCall(frameIds: List<Long>): Long {
        val copies = ArrayList<VariantSlot>()
        val count = withBindingLock {
            var removed = 0L
            for (id in frameIds) {
                val entry = incoming[id] ?: continue
                if (entry.slot != null && !entry.frameCopy) continue
                incoming.remove(id)
                if (entry.frameCopy) entry.slot?.let { copies.add(it) }
                removed++
            }
            elementCopyDrops += copies.size
            removed
        }
        // Destroyed outside the lock: a Callable's last reference can free a CallableCustom and reenter the language.
        copies.forEach { it.destroy() }
        return count
    }

    /**
     * Called from `siFree` next to [releaseOwner]: a retained callable belongs to the instance that retained it,
     * so it cannot outlive that instance any more than a closure can.
     */
    fun releaseIncoming(ownerId: Long): Long {
        val ids = withBindingLock { incomingByOwner.remove(ownerId) ?: emptyList<Long>() }
        var released = 0L
        for (id in ids) {
            val entry = withBindingLock { incoming.remove(id) } ?: continue
            entry.slot?.destroy()
            withBindingLock { heldReleased++ }
            released++
        }
        return released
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
     *
     * Handouts are dropped here too. GDScript may still hold copies of one — that is what a handout is *for* —
     * and those copies keep the `CallableCustom` alive on their own reference; what dies is our registration, so
     * the next call into it is a registry miss that answers INVALID_METHOD.
     */
    fun releaseOwner(ownerId: Long): Long {
        val ids = withBindingLock { byOwner.remove(ownerId) ?: emptyList<Long>() }
        var released = 0L
        for (id in ids) {
            val connection = withBindingLock { byId.remove(id) } ?: continue
            // A handout was never in a signal list, so there is no `disconnect` to ask for.
            if (connection.targetId != 0L) signalMethod("disconnect", DISCONNECT_HASH, connection)
            // `disconnect = false`: this release is the `droppedOnFree` line of the ledger, not an explicit one.
            drop(connection, disconnect = false)
            withBindingLock { if (connection.targetId == 0L) handoutDrops++ else droppedOnFree++ }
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
     *
     * `conn_created` counts *every* custom callable, handouts included, because `free_func` cannot tell them
     * apart; `conn_handouts` is the breakdown, and the two ending-routes add up as
     * `created = disconnected + dropped_on_free + handout_drops`. The incoming side is our own memory, so it
     * balances against nothing outside: `cb_held = cb_held_drops + cb_held_live`.
     */
    fun stateUnderLock(): String =
        "conn_created=$created conn_open=$opened conn_disconnected=$disconnected " +
            "conn_dropped_on_free=$droppedOnFree conn_refused_connect=$refusedConnect " +
            "conn_live=${byId.size} conn_calls=$calls conn_miss=$refusedMiss " +
            "conn_dead_owner=$refusedDeadOwner conn_bad_arg=$refusedArgument conn_engine_freed=$engineFreed " +
            "conn_bind_fail=$bindFails conn_handouts=$handouts conn_handout_drops=$handoutDrops " +
            "conn_handout_live=${byId.count { it.value.targetId == 0L }} conn_slot_bad=$slotBad " +
            "cb_held=$held cb_held_drops=$heldReleased cb_hold_fail=$holdFails " +
            "cb_held_live=${incoming.count { it.value.slot != null && !it.value.frameCopy }} " +
            "cb_borrowed=$borrowed cb_invoke=$invokes cb_invoke_fail=$invokeFails cb_stale=$stale " +
            "cb_elem_copies=$elementCopies cb_elem_drops=$elementCopyDrops " +
            "cb_elem_live=${incoming.count { it.value.frameCopy }} " +
            "cb_borrow_live=${incoming.count { it.value.slot == null }}"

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

    private fun detachIncoming(id: Long): Incoming? {
        val entry = incoming.remove(id) ?: return null
        if (entry.slot != null) {
            incomingByOwner[entry.ownerId]?.let { peers ->
                peers.remove(id)
                if (peers.isEmpty()) incomingByOwner.remove(entry.ownerId)
            }
        }
        return entry
    }

    /**
     * Gives back the reference `callable_custom_create2` handed us, then frees the slot it was built in.
     *
     * `variant_get_ptr_destructor(CALLABLE)` takes the **raw payload** address, which for a CALLABLE Variant is
     * the `Callable` itself (see the note on `stringNameEquals` in Marshalling.kt), so this runs `~Callable`,
     * which unrefs the custom and deletes it at zero
     * ([core/variant/callable.cpp:438-445](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L438)).
     */
    private fun drop(connection: Connection, disconnect: Boolean) {
        val slot = connection.callable ?: return
        connection.callable = null
        Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE)?.invoke(slot)
        nativeHeap.free(slot)
        if (disconnect) withBindingLock { disconnected++ }
    }

    /**
     * Builds the engine's `Callable` for one of our closures in a slot of its own, and returns that slot.
     *
     * The slot is [CALLABLE_WORDS] wide and the word witness is not decoration: the first version of this file
     * allocated one 8-byte pointer slot and `callable_custom_create2` wrote 16 bytes into it, which is a heap
     * overflow whose only symptom was that the upper word — the `CallableCustom *` — had to survive on borrowed
     * memory. Reading it back is the cheapest way to know the engine really built a custom callable here.
     */
    private fun createCallable(id: Long, ownerId: Long, exportResult: Boolean = false, methodArity: Int? = null): CPointer<COpaquePointerVar>? {
        val create = Gd.callableCustomCreate2 ?: return null
        val slot = nativeHeap.allocArray<COpaquePointerVar>(CALLABLE_WORDS)
        memScoped {
            val info = alloc<GDExtensionCallableCustomInfo2>()
            val tagged: COpaquePointer? = id.toCPointer()
            info.callable_userdata = tagged
            info.token = Gd.library
            info.object_id = ownerId.toULong()
            info.call_func = if (exportResult) staticCFunction(::exportResultCall) else staticCFunction(::callableCall)
            info.is_valid_func = staticCFunction(::callableIsValid)
            info.free_func = staticCFunction(::callableFree)
            info.hash_func = null
            info.equal_func = null
            info.less_than_func = null
            info.to_string_func = null
            info.get_argument_count_func = when (methodArity) {
                0 -> staticCFunction(::methodZeroArgs)
                1 -> staticCFunction(::methodOneArg)
                else -> null
            }
            // "Provided struct can be safely freed once the function returns": the engine copies what it needs.
            create.invoke(slot, info.ptr)
        }
        // `Callable(CallableCustom *)` zeroes `object` and then assigns the custom
        // (core/variant/callable.cpp:416-423), so word 1 is that pointer and must not be null. Word 0 is the
        // `StringName method`, which the custom constructor leaves empty.
        val custom = slot[(CALLABLE_WORDS - 1).toLong()]
        if (custom == null) {
            nativeHeap.free(slot)
            withBindingLock { slotBad++ }
            report("callable_custom_create2 produced no CallableCustom for connection $id")
            return null
        }
        return slot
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
        val connection = find(id) ?: return false
        if (!ownerAlive(connection)) return false
        if (connection.methodArity == 0) {
            noteRefusedArgument()
            return false
        }
        return invokeHandler(connection, listOf(SArg.Number(value)))
    }

    /** [dispatch] for a typed connection: [values] is the snapshot [readSignalArguments] took of the emission. */
    fun dispatchValues(id: Long, values: List<SArg>): Boolean = dispatchArgs(id, SignalSnapshot(values, emptyList()))

    /**
     * The one guarded entry a *typed* fire takes, from either side.
     *
     * [SignalSnapshot.borrowIds] are the CALLABLE arguments this emission carried: pointer tickets into the emitter's
     * argument array, valid only while the handler runs. Ending them here — on every path, including the refusals
     * before the handler and an exception inside it — is what makes a connection's borrow expire exactly like a method
     * frame's, so a handler that stored the callable and called it next frame gets [stale] rather than a pointer the
     * emitter already released.
     */
    fun dispatchArgs(id: Long, snapshot: SignalSnapshot): Boolean {
        try {
            val connection = find(id) ?: return false
            if (!ownerAlive(connection)) return false
            val arity = connection.methodArity
            if (arity != null && (snapshot.values.size != arity || (arity == 1 && snapshot.values[0] !is SArg.Number))) {
                noteRefusedArgument()
                return false
            }
            return invokeHandler(connection, snapshot.values)
        } finally {
            if (snapshot.borrowIds.isNotEmpty()) endCall(snapshot.borrowIds)
        }
    }

    /** The lookup every fire path shares, including the counters: a miss is a refusal, not a crash. */
    private fun find(id: Long): Connection? = withBindingLock {
        val connection = byId[id]
        if (connection == null) refusedMiss++ else calls++
        connection
    }

    private fun ownerAlive(connection: Connection): Boolean {
        if (connection.editorOwned) return NodeAccess.isAlive(connection.ownerId)
        if (KotlinScriptType.instanceState(connection.ownerId) != null) return true
        withBindingLock { refusedDeadOwner++ }
        return false
    }

    fun dispatchFileSystemMenu(id: Long, context: FileSystemMenuContext): Boolean {
        val connection = find(id) ?: return false
        val handler = connection.fileSystemMenuHandler ?: return false
        if (!ownerAlive(connection)) return false
        return invokeHandler(connection) { handler(context) }
    }

    fun dispatchSceneTreeMenu(id: Long, context: SceneTreeMenuContext): Boolean {
        val connection = find(id) ?: return false
        val handler = connection.sceneTreeMenuHandler ?: return false
        if (!ownerAlive(connection)) return false
        return invokeHandler(connection) { handler(context) }
    }

    fun dispatchScriptCodeMenu(id: Long, context: ScriptCodeMenuContext): Boolean {
        val connection = find(id) ?: return false
        val handler = connection.scriptCodeMenuHandler ?: return false
        if (!ownerAlive(connection)) return false
        return invokeHandler(connection) { handler(context) }
    }

    fun dispatchEditorPathMenu(id: Long, context: EditorPathMenuContext): Boolean {
        val connection = find(id) ?: return false
        val handler = connection.editorPathMenuHandler ?: return false
        if (!ownerAlive(connection)) return false
        return invokeHandler(connection) { handler(context) }
    }

    fun dispatchEditorObjectMenu(id: Long, context: EditorObjectMenuContext): Boolean {
        val connection = find(id) ?: return false
        val handler = connection.editorObjectMenuHandler ?: return false
        if (!ownerAlive(connection)) return false
        return invokeHandler(connection) { handler(context) }
    }

    fun dispatchExportResult(id: Long, args: CPointer<GDExtensionConstVariantPtrVar>?, count: Long): Long {
        val connection = withBindingLock {
            byId[id]?.takeIf { it.exportResultHandler != null }?.also { calls++ }
        } ?: return GodotError.FAILED.value
        val handler = requireNotNull(connection.exportResultHandler)
        if (!Thread.isMainThread() || !ownerAlive(connection)) return GodotError.FAILED.value
        var code = GodotError.FAILED.value
        if (!invokeHandler(connection) { code = handler(args, count).value }) return GodotError.FAILED.value
        return code.takeIf { it in GodotError.OK.value..GodotError.ERR_PRINTER_ON_FIRE.value }
            ?: GodotError.FAILED.value
    }

    private fun invokeHandler(connection: Connection, values: List<SArg>): Boolean {
        val handler = connection.handler ?: return false
        return invokeHandler(connection) { handler(SignalArgs(values)) }
    }

    private fun invokeHandler(connection: Connection, run: () -> Unit): Boolean {
        // The last guard is the exception boundary: a closure that throws reaches a C function pointer, and an
        // exception unwinding out of one ends the process. §5quater's funnel is the same funnel here.
        // Matrix 5.7 — a closure has no declaration line of its own; its owner's file is the source it reports.
        val ownerFile = KotlinScriptType.instanceState(connection.ownerId)?.let { generatedScriptClasses[it.scriptName]?.sourcePath }.orEmpty()
        val ran = userBoundary("Callable.${connection.signal}", false, ownerFile) {
            // P5-301 — a closure is the second entry into user code, so it mounts its owner too: a reference
            // counted property read inside a signal handler takes its lease for the instance that connected it.
            ScriptOwner.withOwner(KotlinScriptType.instanceState(connection.ownerId)?.scriptUser) { run() }
            true
        }
        // P0-2 — a closure is the second entry point into user code, and a field it assigns goes stale exactly like
        // one a method body assigns: no callback announces either. `siCall` reconciles on its own way out; this is the
        // same rule here, reached by owner id because a connection carries no `ScriptInstanceData`.
        if (!connection.editorOwned) KotlinScriptType.reconcilePropertyLeases(connection.ownerId)
        return ran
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
    val arity = CallableBridge.methodArity(id)
    if (arity != null && argumentCount != arity.toLong()) {
        CallableBridge.noteRefusedArgument()
        error?.pointed?.apply {
            this.error = if (argumentCount < arity) GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS
                else GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
            expected = arity
        }
        return
    }
    // A legacy `(Long) -> Unit` connection keeps its own gate: one engine INT or a counted refusal, answered
    // *before* the handler runs so `closure_probe` case G1 measures the guard rather than a boundary exception.
    if (CallableBridge.isLegacy(id)) {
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
        return
    }
    val menuType = CallableBridge.editorMenuType(id)
    if (menuType != null) {
        if (argumentCount != 1L) {
            CallableBridge.noteRefusedArgument()
            error?.pointed?.apply {
                this.error = if (argumentCount < 1L) GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS
                    else GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
                expected = 1
            }
            return
        }
        val dispatched = when (menuType) {
            EditorMenuType.FILE_SYSTEM -> readFileSystemMenuContext(args?.get(0))?.let { CallableBridge.dispatchFileSystemMenu(id, it) }
            EditorMenuType.SCENE_TREE -> readSceneTreeMenuContext(args?.get(0))?.let { context ->
                // A well-formed context containing a stale selection is a normal editor cancellation.
                context.selectedNodes == null || CallableBridge.dispatchSceneTreeMenu(id, context)
            }
            EditorMenuType.SCRIPT_CODE -> readScriptCodeMenuContext(args?.get(0))?.let { context ->
                context.editor == null || CallableBridge.dispatchScriptCodeMenu(id, context)
            }
            EditorMenuType.PATH -> readEditorPathMenuContext(args?.get(0))?.let { CallableBridge.dispatchEditorPathMenu(id, it) }
            EditorMenuType.OBJECT -> readEditorObjectMenuContext(args?.get(0))?.let { context ->
                val current = when (context) {
                    is EditorObjectMenuContext.Canvas -> context.hoveredItems?.isNotEmpty() == true
                    is EditorObjectMenuContext.InspectorProperty -> context.row != null
                }
                !current || CallableBridge.dispatchEditorObjectMenu(id, context)
            }
        }
        if (dispatched == null) {
            CallableBridge.noteRefusedArgument()
            error?.pointed?.apply {
                this.error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
                argument = 0
                expected = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toInt()
            }
        } else if (!dispatched) {
            error?.pointed?.apply {
                this.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
                argument = -1
                expected = -1
            }
        }
        return
    }
    // A typed connection reads whatever the emitter passed — zero, one, or several arguments. `argument_count` is
    // the emitter's and this layer does not police it: an emission of the wrong shape for the handler is reported
    // by the getter the handler asked for, not by an arity guess made here.
    if (!CallableBridge.dispatchArgs(id, readSignalArguments(args, argumentCount))) {
        error?.pointed?.apply {
            this.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            argument = -1
            expected = -1
        }
    }
    // `returnSlot` is left alone on purpose: the engine passes a live NIL Variant
    // (script_language_extension.h:950 with variant.h:168), and a Unit-returning handler has nothing to write.
}

/** The scoped editor exporter supplies an initialized NIL return slot for the native Error. */
@Suppress("unused")
private fun exportResultCall(
    userdata: COpaquePointer?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    returnSlot: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    error?.pointed?.apply {
        this.error = GDEXTENSION_CALL_OK
        argument = 0
        expected = 0
    }
    val code = CallableBridge.dispatchExportResult(readId(userdata), args, argumentCount)
    variantWriteInt(returnSlot, code)
}

private fun methodZeroArgs(data: COpaquePointer?, valid: CPointer<UByteVar>?): GDExtensionInt {
    valid?.pointed?.value = callableIsValid(data)
    return 0L
}

private fun methodOneArg(data: COpaquePointer?, valid: CPointer<UByteVar>?): GDExtensionInt {
    valid?.pointed?.value = callableIsValid(data)
    return 1L
}

/** The engine asks this before invoking, and drops the connection when it answers false. */
@Suppress("unused")
private fun callableIsValid(userdata: COpaquePointer?): GDExtensionBool =
    if (CallableBridge.isLive(readId(userdata))) 1.toUByte() else 0.toUByte()

/** Fires when the *last* reference to the `Callable` dies — ours, the engine's, whichever released it last. */
@Suppress("unused")
private fun callableFree(userdata: COpaquePointer?) = CallableBridge.noteEngineFreed()
