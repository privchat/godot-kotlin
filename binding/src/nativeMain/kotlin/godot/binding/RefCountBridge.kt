@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*
import kotlin.concurrent.AtomicReference

/**
 * Reference counting of engine objects, from inside the extension.
 *
 * `Ref<T>` is a C++ template whose only member is the pointer (core/object/ref_counted.h:59-60), and 4.8
 * exports no proc that creates or owns one — `ref_set_object` only fills a `Ref` slot the *engine*
 * allocated. The official way for an extension to hold a refcounted object is therefore the ClassDB-bound
 * methods on the class itself, `RefCounted.reference` / `RefCounted.unreference`
 * (core/object/ref_counted.cpp:63-67), and those two are exactly what `Ref<T>` calls internally
 * (`ref_pointer` → `reference()`, ref_counted.h:67-88; `unref` → `unreference()` + `memdelete`,
 * ref_counted.h:200-213). Using them keeps the destruction contract intact: `unreference()` returning true
 * means *this caller* owns the deletion, so `object_destroy` has to follow it.
 *
 * Both methods share one compat hash because they share a signature (`bool()`), and the hash is read out
 * of `extension_api.json` rather than guessed. A NULL `p_args` is valid: `method_bind_ptrcall` passes the
 * array straight to the method, which reads no arguments.
 */
internal object RefCountBridge {
    private const val REFCOUNT_METHOD_HASH: GDExtensionInt = 2240911060L

    /** Method binds are resolved once and cached; `RefCounted` is a built-in class, so they never change. */
    private var referenceBind: COpaquePointer? = null
    private var unreferenceBind: COpaquePointer? = null

    var refsTaken = 0L
        private set
    var refsTakeFailed = 0L
        private set
    var refsReleased = 0L
        private set
    var refsDestroyed = 0L
        private set
    var bindLookupFails = 0L
        private set
    var deferredPushed = 0L
        private set
    var deferredDropped = 0L
        private set

    /** Deferred entries still waiting for a main-thread drain; bumped on push, dropped on release. */
    var deferredPending = 0L
        private set

    /**
     * The counters, and only the counters. [deferRelease] is reached from `_load` on a WorkerThreadPool thread
     * (scene/threaded_load.gd: `load_off=10 load_main=0`) while [drainDeferred] runs on the main thread at `_frame`,
     * so these `Long`s have two writers — and the drivers assert them absolutely. The CAS stack below stays
     * lock-free; this is the one place the numbers beside it are made atomic, deliberately kept out of the
     * `reference`/`unreference`/`object_destroy` calls so no engine call is ever taken under [BindingLock].
     */
    private fun bump(field: String, by: Long) {
        withBindingLock {
            when (field) {
                "taken" -> refsTaken += by
                "take_fail" -> refsTakeFailed += by
                "release" -> refsReleased += by
                "destroy" -> refsDestroyed += by
                "bind_fail" -> bindLookupFails += by
                "pushed" -> deferredPushed += by
                "dropped" -> deferredDropped += by
                "pending" -> deferredPending += by
            }
        }
    }

    private fun methodBind(method: String): COpaquePointer? {
        withBindingLock {
            val cached = if (method == "reference") referenceBind else unreferenceBind
            cached?.let { return it }
        }
        val found = Gd.getMethodBind?.invoke(
            cachedStringName("RefCounted").address,
            cachedStringName(method).address,
            REFCOUNT_METHOD_HASH,
        )
        withBindingLock {
            if (method == "reference") referenceBind = found else unreferenceBind = found
            if (found == null) bindLookupFails++
        }
        return found
    }

    /** `PtrToArg<bool>::EncodeT` is uint8_t, so the return slot is one byte. */
    private fun callBool(bind: COpaquePointer?, objectPtr: GDExtensionObjectPtr?): Boolean? {
        val ptrcall = Gd.methodBindPtrcall ?: return null
        memScoped {
            val result = alloc<UByteVar>()
            ptrcall.invoke(bind, objectPtr, null, result.ptr)
            return result.value != 0.toUByte()
        }
    }

    /**
     * Takes one reference. False when the object is already dead — `reference()` reports that by returning
     * false without touching the count (core/object/ref_counted.cpp:74-89), which is why the caller has to
     * roll back instead of carrying a dangling pointer.
     */
    fun reference(objectPtr: GDExtensionObjectPtr?): Boolean {
        if (objectPtr == null) return false
        val bind = methodBind("reference") ?: return false
        val taken = callBool(bind, objectPtr) ?: return false
        if (taken) bump("taken", 1) else bump("take_fail", 1)
        return taken
    }

    /** The live pointer behind an object id, or null once the object is gone. */
    fun pointerOf(id: Long): GDExtensionObjectPtr? = Gd.objectFromId?.invoke(id.toULong())

    /**
     * Drops one reference, and destroys the object when the engine says it may die. Returns whether this
     * call destroyed it.
     */
    fun release(objectPtr: GDExtensionObjectPtr?): Boolean {
        if (objectPtr == null) return false
        val bind = methodBind("unreference") ?: return false
        val died = callBool(bind, objectPtr) ?: return false
        bump("release", 1)
        if (died) {
            Gd.objectDestroy?.invoke(objectPtr)
            bump("destroy", 1)
        }
        return died
    }

    // --- deferred release ---------------------------------------------------------------

    /**
     * One entry of a lock-free stack. The loader loop that calls `_load` is
     * `ResourceFormatLoader::recognize_path`/`load` (core/io/resource_loader.cpp:284-293) and its task body
     * runs on a `WorkerThreadPool` thread (`_run_load_task`, :339 reads the pool's thread index), while the
     * drain belongs to the language `_frame`, i.e. the main thread. A CAS stack is the smallest structure
     * that makes push and drain safe against each other without dragging in a mutex; the sentinel node keeps
     * the element type non-null so the atomics API has nothing to argue about, and it is never released.
     */
    private class Deferred(val objectPtr: GDExtensionObjectPtr?, val next: Deferred?)

    private val deferredSentinel = Deferred(null, null)
    private val deferredHead = AtomicReference(deferredSentinel)

    /**
     * Keeps one construction reference until the next drain. A C++ loader holds it only until the engine
     * adopts the returned Variant (`Ref<Resource> r = res;` at :165-182, then the loader's own `Ref` dies
     * at the end of the same call); an extension cannot act after its virtual returns, so the hand-over
     * window ends at the next `_frame` instead.
     */
    fun deferRelease(objectPtr: GDExtensionObjectPtr?) {
        if (objectPtr == null) return
        while (true) {
            val current = deferredHead.value
            if (deferredHead.compareAndSet(current, Deferred(objectPtr, current))) {
                bump("pushed", 1)
                bump("pending", 1)
                return
            }
        }
    }

    /**
     * Pops and drops the whole stack pushed so far. Called from `_frame` (main thread) and at deinitialize.
     * One snapshot per call: a failed CAS means a pusher won the race, and whatever it added is drained by
     * the next frame, so neither drainer nor pusher can be starved and no entry is released twice.
     *
     * Walking the popped chain is safe without a lock because `objectPtr` and `next` are vals written before the
     * CAS that published the node, and the drainer's own CAS is the acquire that orders the reads after it.
     */
    fun drainDeferred(): Long {
        val stack = deferredHead.value
        if (stack === deferredSentinel) return 0L
        if (!deferredHead.compareAndSet(stack, deferredSentinel)) return 0L
        var dropped = 0L
        var node: Deferred? = stack
        while (node !== deferredSentinel && node != null) {
            release(node.objectPtr)
            dropped++
            bump("dropped", 1)
            bump("pending", -1)
            node = node.next
        }
        return dropped
    }

    /**
     * The counters as one line, for the two `probe_state` snapshots that embed them. Named for the contract: the
     * caller holds [BindingLock], which is exactly what the two probes do, and the mutex is not recursive.
     */
    fun stateUnderLock(): String =
        "ref_take=$refsTaken ref_take_fail=$refsTakeFailed ref_release=$refsReleased " +
            "ref_destroy=$refsDestroyed pending_release=$deferredPending ref_bind_fail=$bindLookupFails"
}

/**
 * Which script instance owns which reference.
 *
 * A `RefCounted` wrapper handed to user code borrows nothing by default — see `godot.scripting.RefCounted`. A
 * wrapper that *does* own a reference registers it here against the script instance that took it, so
 * [releaseAll] can give those references back when that instance dies. Without that step a Kotlin field holding
 * a resource keeps the resource alive past the object that was supposed to own it, which is how a reference
 * cycle turns into a permanent leak in a language layer that has no cycle collector.
 *
 * The map is shared state in the sense of §5ter: an owner can be created on a WorkerThreadPool thread
 * (`.kt` loading) and freed on whichever thread dropped the last reference, so both halves sit under
 * [BindingLock]. `RefCounted.unreference` is an engine call, so the release itself runs *after* the lock is
 * dropped — the locked region only detaches the list.
 */
internal object OwnedRefs {
    private class Lease(val owner: Any, val handleId: Long)
    private val byOwner = HashMap<Any, MutableSet<Long>>()
    private val leases = HashMap<Long, Lease>()
    private var nextTicket = 1L

    var opened = 0L
        private set
    var released = 0L
        private set
    var droppedOnFree = 0L
        private set
    var alreadyGone = 0L
        private set

    fun requireOwner(owner: godot.scripting.GodotScript) {
        withBindingLock {
            check(KotlinScriptType.isCurrentInstanceUnderLock(owner)) {
                "Reference owner ${owner.instanceId} is not the current mounted Kotlin script instance"
            }
        }
    }

    /** Register one already-taken reference. A ticket is unique even after set_script on the same node. */
    fun register(owner: godot.scripting.GodotScript, handleId: Long): Long = withBindingLock {
        check(KotlinScriptType.isCurrentInstanceUnderLock(owner)) {
            "Reference owner ${owner.instanceId} is not the current mounted Kotlin script instance"
        }
        addLease(owner.referenceIdentity, handleId)
    }

    /**
     * Register one already-taken reference against a bare owner identity, with no current-instance check.
     *
     * [register] refuses when the caller is not the script instance this thread has mounted, which is the right rule
     * for user code: a wrapper built on a WorkerThreadPool thread must not claim to be owned by whatever script
     * happens to be dispatched there. The property channel reaches here from inside `_set`, where the dispatcher
     * *is* the proof of ownership — the engine called us on this instance — and a `check` that threw would have to
     * cross the engine boundary to be reported anywhere. Same identity [releaseAll] drains by, so a property's
     * references are reclaimed exactly like a field's.
     */
    fun registerIdentity(identity: Any, handleId: Long): Long = withBindingLock {
        addLease(identity, handleId)
    }

    /** The insertion both halves above share. [BindingLock] is held. */
    private fun addLease(identity: Any, handleId: Long): Long {
        val ticket = nextTicket++
        leases[ticket] = Lease(identity, handleId)
        byOwner.getOrPut(identity) { mutableSetOf() }.add(ticket)
        opened++
        return ticket
    }

    fun isRegistered(ticket: Long): Boolean = withBindingLock { leases.containsKey(ticket) }

    /**
     * The object a ticket was taken on, or null once the ticket is gone.
     *
     * [PropertyRefs.reconcile] matches the tickets a property holds against the ids its field names *now*, and a
     * ticket is an opaque number: without this the diff could only be "release everything, take everything", which
     * would drop a resource to zero between the two halves. Reading the id costs one lock acquisition per ticket and
     * makes the diff exact instead.
     */
    fun handleIdOf(ticket: Long): Long? = withBindingLock { handleIdOfUnderLock(ticket) }

    /**
     * [handleIdOf] for a caller that already holds [BindingLock] — [PropertyRefs.removeLease], which has to match a
     * ticket against an id *inside* the locked region that also edits the lease list. The mutex is not recursive, so
     * composing the two the other way round is the deadlock [BindingLock]'s second rule names.
     */
    fun handleIdOfUnderLock(ticket: Long): Long? = leases[ticket]?.handleId

    /** Remove one lease and account for its release while holding BindingLock. */
    private fun detachLeaseUnderLock(ticket: Long): Lease? {
        val lease = leases.remove(ticket) ?: return null
        byOwner[lease.owner]?.let { peers ->
            peers.remove(ticket)
            if (peers.isEmpty()) byOwner.remove(lease.owner)
        }
        released++
        return lease
    }

    /** Claim exactly this lease once, then return its reference outside the lock (engine calls may reenter). */
    fun release(ticket: Long): Boolean {
        val lease = withBindingLock {
            detachLeaseUnderLock(ticket).also { if (it == null) alreadyGone++ }
        } ?: return false
        return RefCountBridge.pointerOf(lease.handleId)?.let { RefCountBridge.release(it) } ?: false
    }

    /**
     * Move the current author's lease out of the ledger without dropping its native reference.
     * Publish while that reference is still valid, then return it even if the receiver refuses it.
     */
    fun handoff(owner: godot.scripting.GodotScript, ticket: Long, handleId: Long, publish: (Long) -> Boolean): Boolean {
        val lease = withBindingLock {
            val current = leases[ticket] ?: return@withBindingLock null
            if (current.owner !== owner.referenceIdentity || current.handleId != handleId ||
                !KotlinScriptType.isCurrentInstanceUnderLock(owner)) return@withBindingLock null
            detachLeaseUnderLock(ticket)
        } ?: return false
        return try {
            publish(lease.handleId)
        } finally {
            RefCountBridge.pointerOf(lease.handleId)?.let { RefCountBridge.release(it) }
        }
    }

    /** Claim this incarnation's remaining leases; concurrent explicit release cannot claim them again. */
    fun releaseAll(owner: godot.scripting.GodotScript): Long {
        val detached = withBindingLock {
            val tickets = byOwner.remove(owner.referenceIdentity) ?: emptySet<Long>()
            val found = tickets.mapNotNull { leases.remove(it) }
            droppedOnFree += found.size.toLong()
            found
        }
        for (lease in detached) {
            RefCountBridge.pointerOf(lease.handleId)?.let { RefCountBridge.release(it) }
        }
        return detached.size.toLong()
    }

    /**
     * The counters as one line, for [KotlinScriptType.probeState]'s exit snapshot. Named for the contract: the
     * caller holds [BindingLock], the same rule [RefCountBridge.stateUnderLock] follows, and `owned_live` is the
     * exit-balance assertion — a process that ends with an owning wrapper still registered has references the
     * binding took and never gave back.
     */
    fun stateUnderLock(): String =
        "owned_open=$opened owned_released=$released owned_dropped_on_free=$droppedOnFree " +
            "owned_gone=$alreadyGone owned_live=${leases.size}"
}
