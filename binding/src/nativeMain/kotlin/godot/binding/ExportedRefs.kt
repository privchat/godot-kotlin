package godot.binding

import godot.scripting.GodotObject
import godot.scripting.GodotScript

/**
 * The write-time half of the exported-property ownership rule — the code the accessors the generator appends to
 * every reference-bearing `@Export var` actually call.
 *
 * **Why this exists rather than a callback.** `@Export var style: RefCounted? = null` is a field of the *user's*
 * class, so `style = other` inside a method body is an ordinary Kotlin write: it never reaches `Object::set`, and
 * there is no compiler plugin here to rewrite it. The interception happens at build time instead —
 * `script-tables.gradle.kts` emits, beside the engine-facing table, a **line-preserving** copy of every script
 * source in which such a declaration carries an accessor:
 *
 * ```
 * @Export var style: RefCounted? = null set(value) { …take(…); field = value; …install(…) }
 * ```
 *
 * The compiled copy lives in `build/generated/godotScriptSources/`; `deployScriptSources` keeps deploying the
 * author's original bytes, and the rewrite only ever *appends* to a declaration's last line, so every line number
 * in the file — the ones the debugger's table, the symbolicator and the compile-error assertions all read — is
 * unchanged.
 *
 * **One rule, both channels.** The engine's `set` reaches the same accessor: `siSet`'s generated write assigns
 * `user.style`, so the take-install-release below is the only place a property lease is ever taken, and the two
 * channels cannot drift. The order is the design: take the new credential *before* the field is installed and
 * release the old one *after*, so re-assigning the same resource never drops it to zero, and a value the engine
 * channel refuses never reaches the assignment at all (the refusal happens in `readPropertyValue` or in the
 * generated write, both before it) — which is why `siSet` has no rollback of its own.
 *
 * **Containers own their elements, and the container the property names is the author's own object.** A
 * `List<RefCounted>` field can be changed without being assigned — `packAlias.add(x)` mutates the list the field
 * already names, and no accessor runs — so the setter alone is not enough and a read is too late. The build-time
 * rewrite therefore makes the object the author holds an [OwnedContainer] in the first place, whose every mutation
 * takes or gives back a credential *inside the mutating call* ([godot.binding.OwnedContainers]), and [reattach] only
 * moves this property's claim onto it — it wraps nothing, so the identity `pack === packAlias` survives the write.
 * A spelling that could hand the setter a container this layer does not own is refused by the generator rather than
 * patched up afterwards. [settle] on the getter and [PropertyRefs.reconcile] at the end of every dispatch into user
 * code stay as defence lines behind it; neither is what owns an element any more.
 *
 * Nothing here may throw: these calls sit between the engine's `Object::set` and a Kotlin field write, and 4.8 has
 * no exception channel on either side. A failure is therefore an answer plus a counter (`prop_lease_fail`,
 * `prop_write_detached`, `prop_write_raw_refused`), never a throwable, and registration goes through
 * [OwnedRefs.registerIdentity] rather than
 * the checked `register` for the same reason [PropertyRefs] gives.
 */
internal object ExportedRefs {
    /**
     * The state this write belongs to, or null when the incarnation is not the mounted one.
     *
     * Reference equality on `scriptUser` is the whole test: it rejects a script object whose node has been
     * re-scripted (the registry now answers a *different* state for that owner id) and one whose instance was
     * already freed. Taking a reference on behalf of either would be a leak that nothing reclaims —
     * [OwnedRefs.releaseAll] drains by the identity of the state that dies, and a detached incarnation is not it.
     * [godot.binding.ContainerRefs] asks the same question for a container mutation, which is why this is not
     * private: a claim whose owner has been re-scripted must take nothing, for the same reason a write must not.
     */
    fun stateOf(owner: GodotScript): ScriptObject? {
        val ownerId = owner.instanceId
        if (ownerId == 0L) return null
        val state = KotlinScriptType.instanceState(ownerId) ?: return null
        return if (state.scriptUser === owner) state else null
    }

    /**
     * The container setter's middle step: move this property's claim from [previous] to [value], changing nothing else.
     *
     * **It never wraps and never copies.** The value the field is about to name is the value the author is holding, so
     * `pack === packAlias` stays true and `packAlias.add(x)` is a mutation of the very object the property names. What
     * makes that object an [OwnedContainer] is the build-time rewrite, which turns the covered factory spelling the
     * author wrote into [OwnedContainers.listOf] — not anything done here at the moment of assignment.
     *
     * A value that is *not* an [OwnedContainer] never reaches this cell: [take] runs first in the same accessor and
     * answers null for one, which the accessor turns into `?: return`, so the field, its tickets and the previous
     * container's claim are all still exactly what they were (`prop_write_raw_refused`). The `prop_container_raw`
     * count below is therefore the second line, not the first — it is what would speak if a future accessor ever
     * reordered the two, and the probe asserts it stays at zero absolutely rather than only inside a delta.
     *
     * Detaching [previous] is what makes the claim follow the property rather than the object: after `pack = listOf()`
     * the list `pack` used to name owes `pack` nothing, so a later `packAlias.add(x)` takes no reference and
     * `fresh.release()` is allowed to be the end of that resource. Skipping it when `previous === value` is what makes
     * `pack = pack` harmless.
     */
    fun reattach(owner: GodotScript, name: String, previous: Any?, value: Any?) {
        val claim = ContainerClaim(owner, name)
        if (previous !== value) {
            val from = previous as? OwnedContainer
            if (from != null && from.claims.detach(claim)) KotlinScriptType.count("prop_container_detach")
        }
        val existing = value as? OwnedContainer
        if (existing != null) {
            if (existing.claims.attach(claim)) KotlinScriptType.count("prop_container_attach")
            return
        }
        if (value is List<*> || value is Map<*, *>) KotlinScriptType.count("prop_container_raw")
    }

    /** The reference-counted ids a Kotlin value names — one per occurrence, none for a node or a scalar. */
    private fun refCountedIds(value: Any?): List<Long> {
        val ids = when (value) {
            null -> return emptyList()
            is GodotObject -> listOf(value.instanceId)
            is List<*> -> value.mapNotNull { (it as? GodotObject)?.instanceId }
            is Map<*, *> -> value.values.mapNotNull { (it as? GodotObject)?.instanceId }
            else -> return emptyList()
        }
        return ids.filter { it != 0L && NodeAccess.isRefCounted(it) }
    }

    private fun namedIds(value: Any?): HashMap<Long, Int> {
        val named = HashMap<Long, Int>()
        for (id in refCountedIds(value)) named[id] = (named[id] ?: 0) + 1
        return named
    }

    /**
     * Step 1 of a write: one reference per `RefCounted` [value] names, as tickets — or **null** when this write must
     * not happen at all.
     *
     * Null is the refusal the accessor turns into `?: return`, so the field keeps its old value and the old tickets
     * stay installed: nothing is unheld, and the write simply does not take effect. Two shapes answer it, and both are
     * refused **before** anything is taken, assigned or detached:
     *
     *  * a container this layer does not own — a `List`/`Map` that is not an [OwnedContainer]
     *    (`prop_write_raw_refused`). Its elements could be covered by tickets taken here, but the *changes* to it
     *    could not: `pack.add(x)` through a raw container is a mutation nothing sees, so the element it puts in is
     *    unheld from the moment it lands. Refusing is the only answer that does not involve copying, and copying is
     *    forbidden because it would break `pack === packAlias`. Every channel that legitimately reaches a setter
     *    builds an owning container — the script channel through the build-time factory rewrite, the engine channel
     *    through `owningList`, and the state constructor's own seeding through `seedLiteral` — so in a shipped build
     *    this counter stays at zero and is asserted at zero absolutely. What it is for is the shape no static pass can
     *    see: a value that reached the field from somewhere this layer cannot prove, which must not be allowed to
     *    dangle silently just because the proof was lexical.
     *  * a value naming an already-freed `RefCounted` ([godot.binding.ContainerRefs.namesFreed], `prop_take_dead`),
     *    the same rule the container path enforces by throwing — the difference is only the channel, because 4.8 gives
     *    `Object::set` no exception to carry it on.
     *
     * An empty answer means "this write owns nothing", and the caller installs the field either way — a Kotlin
     * assignment of a scalar or of an owning container is not something this layer may refuse. The two shapes that
     * produce one are counted separately:
     * a detached incarnation (`prop_write_detached`, no identity to attribute the lease to) and a reference the
     * engine would not give (`prop_lease_fail`, the object died before the take, which
     * `core/object/ref_counted.cpp:74-89` reports by returning false without touching the count).
     */
    fun take(owner: GodotScript, name: String, value: Any?): List<Long>? {
        if ((value is List<*> || value is Map<*, *>) && value !is OwnedContainer) {
            KotlinScriptType.count("prop_write_raw_refused")
            return null
        }
        if (ContainerRefs.namesFreed(value)) {
            KotlinScriptType.count("prop_take_dead")
            return null
        }
        val ids = refCountedIds(value)
        if (ids.isEmpty()) return emptyList()
        val state = stateOf(owner)
        if (state == null) {
            KotlinScriptType.count("prop_write_detached")
            return emptyList()
        }
        val identity = owner.referenceIdentity
        val tickets = ArrayList<Long>(ids.size)
        for (id in ids) {
            val pointer = RefCountBridge.pointerOf(id)
            if (pointer == null || !RefCountBridge.reference(pointer)) {
                KotlinScriptType.count("prop_lease_fail")
                tickets.forEach { OwnedRefs.release(it) }
                return emptyList()
            }
            tickets.add(OwnedRefs.registerIdentity(identity, id))
            KotlinScriptType.count("prop_write_take")
        }
        return tickets
    }

    /**
     * Step 3 of a write, which the accessor calls *after* `field = value`: install [fresh] as this property's
     * leases and give back the ones they replace.
     *
     * New-before-old is what makes `style = style` harmless and what keeps a replacement alive across the swap;
     * [PropertyRefs.swap] is the same primitive the dispatch-boundary pass uses, and it releases after dropping
     * [BindingLock] because `unreference` can free the resource and reenter the language.
     */
    internal fun takeResourceGroups(owner: GodotScript, className: String, ids: List<Long>): List<Long>? {
        if (ids.isEmpty()) return emptyList()
        if (stateOf(owner) == null) {
            KotlinScriptType.count("prop_write_detached")
            return null
        }
        val tickets = ArrayList<Long>(ids.size)
        for (id in ids) {
            val pointer = if (NodeAccess.isClassOf(id, className)) RefCountBridge.pointerOf(id) else null
            if (pointer == null || !RefCountBridge.reference(pointer)) {
                KotlinScriptType.count("prop_lease_fail")
                for (ticket in tickets) {
                    OwnedRefs.release(ticket)
                    KotlinScriptType.count("prop_nested_rollback")
                }
                return null
            }
            tickets.add(OwnedRefs.registerIdentity(owner.referenceIdentity, id))
            KotlinScriptType.count("prop_write_take")
        }
        return tickets
    }

    fun install(owner: GodotScript, name: String, fresh: List<Long>) {
        val state = stateOf(owner)
        if (state == null) {
            // Nothing to attribute these to, and a lease no owner can be released by is a process-lifetime leak —
            // so hand them straight back instead of installing them.
            if (fresh.isNotEmpty()) {
                KotlinScriptType.count("prop_write_detached")
                fresh.forEach { OwnedRefs.release(it) }
            }
            return
        }
        for (repeat in 0 until PropertyRefs.swap(state, name, fresh)) {
            KotlinScriptType.count("prop_write_release")
        }
    }

    /**
     * The getter's defence line for a container export: settle the tickets against what the value names now, then
     * answer the value untouched.
     *
     * **This is not what owns an element any more** — the [OwnedContainer] the build-time rewrite produced and
     * [reattach] claimed does that inside the mutating call, so on a container from a script source this is a no-op
     * and `prop_settle_changed` stays at zero. What is left for it is a container this layer never saw created: one
     * handed in from outside the script sources, which is what `prop_container_raw` marks. It stays because a read is
     * still better than the dispatch boundary, and [PropertyRefs.align] is the diff both share.
     */
    fun <T> settle(owner: GodotScript, name: String, value: T): T {
        val named = namedIds(value)
        val state = stateOf(owner)
        if (state == null) {
            if (named.isNotEmpty()) KotlinScriptType.count("prop_write_detached")
            return value
        }
        if (PropertyRefs.align(state, name, owner.referenceIdentity, named) > 0) {
            KotlinScriptType.count("prop_settle_changed")
        }
        return value
    }
}
