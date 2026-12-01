package godot.binding

import godot.scripting.GodotObject
import godot.scripting.GodotScript
import godot.scripting.RefCounted

/**
 * The change-time half of the exported-property ownership rule: containers that hold a reference for every
 * `RefCounted` element they contain, and take or give it back **inside the mutating call** rather than at the next
 * read of the property.
 *
 * **Why a container and not a hook on the property.** A scalar export has exactly one write point — the accessor the
 * build-time rewrite appends to the declaration — so `take → field → install` covers it completely. A container has
 * a second, unbounded set of write points: the field keeps naming the *same* list object while its elements change
 * underneath it. `packAlias.add(fresh)` runs no accessor at all, and the only Kotlin-level place that could notice is
 * a later read, which is exactly the granularity [ExportedRefs.settle] had and which is not the contract: between the
 * mutation and that read, `fresh.release()` gives back the creation credential and the element dies while the
 * property still names it. Ownership therefore has to live in the container, the way it lives in the engine's own
 * `Array<Resource>` — containment *is* the reference.
 *
 * **How the user's own `mutableListOf()` becomes one of these.** The container the field names is whatever the author
 * assigned, and a wrapper installed *beside* that value is not a fix: `packAlias = mutableListOf(); pack = packAlias`
 * leaves the author holding the raw list, and mutations through that reference reach the raw list's own methods, never
 * a hook. Wrapping therefore does not make the alias's changes observable, and it does not preserve object identity
 * either — `pack === packAlias` would be false. `script-tables.gradle.kts` instead rewrites the covered factory
 * spellings in the compiled copy of every script source — `mutableListOf` / `arrayListOf` → [OwnedContainers.listOf],
 * `mutableMapOf` / `linkedMapOf` / `hashMapOf` → [OwnedContainers.mapOf] — so the object the author holds *is* the
 * object the property names, with its identity, its aliasing and its storage untouched.
 *
 * **Only where a `RefCounted` can be.** That rewrite is directed by the declared type, not by the factory's name: a
 * call site is rewritten when its effective element type is `RefCounted`, and every other route to a mutable
 * container of `RefCounted` — a constructor spelling, an import alias, a `::` reference, a helper's return type, a
 * cast — is refused at its own line. So `ArrayList<String>(4)` in a formatting helper and
 * `val xs: ArrayList<Long> = arrayListOf()` stay exactly the standard Kotlin they are, and the invariant this file
 * relies on is the one the generator enforces: **a mutable container of `RefCounted` in this process is an
 * [OwnedContainer]**, from script sources and from the engine's own `set` alike ([OwnedContainers.listOfElements]).
 * A `MutableSet` is deliberately not in any of those lists: no export is declared as a set ([objectExportTypes] closes
 * the spellings at `List` and `Map`), so the type system already bars one from backing a reference-bearing property.
 *
 * **Unattached containers do nothing.** [ContainerClaims] is empty until a property installs the container, so the
 * same rewritten factory serves every ordinary list in every script — `arrayListOf(1L, 2L, 3L)` handed to a boundary
 * call, a `var held = mutableListOf<RefCounted>()` read straight back — as a plain delegating list with no bookkeeping.
 * Attaching is what turns the bookkeeping on, and [ExportedRefs.reattach] both attaches on install and detaches the
 * value the property stopped naming, so a container that is no longer an export's value stops taking references for
 * it.
 *
 * **Every mutation is ordered take → mutate → give back**, the same order the property setter uses and for the same
 * reason: the credential for the incoming element exists before the container names it, and the outgoing element's is
 * given back only after the container has stopped naming it, so neither end of the change is ever unheld and
 * `set(index, sameResource)` cannot drop it to zero. A mutation the backing collection refuses releases what was
 * already taken and rethrows — the exception is the collection's own, and swallowing it would turn an
 * `UnsupportedOperationException` into a silent no-op.
 *
 * Views share their parent's claims rather than getting their own, which is what makes `subList(…).clear()`,
 * `iterator().remove()` and `entries.iterator().remove()` owned by the same rule: a view is another name for the same
 * storage, so it answers to the same properties.
 */
internal object OwnedContainers {
    /** The drop-in for `mutableListOf` and `arrayListOf` in a compiled script source. */
    fun <E> listOf(vararg elements: E): MutableList<E> =
        OwnedList(ArrayList(elements.asList()), ContainerClaims())

    /** The drop-in for `mutableMapOf`, `linkedMapOf` and `hashMapOf` in a compiled script source. */
    fun <K, V> mapOf(vararg pairs: Pair<K, V>): MutableMap<K, V> {
        val backing = LinkedHashMap<K, V>()
        for (pair in pairs) backing[pair.first] = pair.second
        return OwnedMap(backing, ContainerClaims())
    }

    /**
     * The container the *engine's* `set` installs, built from the ids `ArrayValue.objects()` answered.
     *
     * The generated write used to be `ids.map { … }`, whose answer is a plain `ArrayList`. That was harmless while
     * [ExportedRefs.reattach] wrapped whatever reached the setter, and it is not harmless now that the setter installs
     * the value it is given: the engine channel would be the one route left that puts a raw mutable container behind
     * a reference-bearing export, reachable from user code by the cast the generator refuses but the runtime cannot.
     * Owning it from birth is what makes "every mutable container of `RefCounted` in this process is an
     * [OwnedContainer]" a statement about both channels rather than only about script sources.
     */
    fun <E> listOfElements(elements: Collection<E>): MutableList<E> =
        OwnedList(ArrayList(elements), ContainerClaims())

    /** [listOfElements] for the `Dictionary` channel. Insertion order is the engine's, so the backing is a `LinkedHashMap`. */
    fun <K, V> mapOfEntries(entries: Map<K, V>): MutableMap<K, V> =
        OwnedMap(LinkedHashMap(entries), ContainerClaims())
}

/** One property's claim on one container: the pair a mutation takes or gives back a credential for. */
internal class ContainerClaim(val owner: GodotScript, val name: String)

/**
 * The claims a container and all of its views answer to.
 *
 * A copy-on-write list read without the lock and written under it: a container can be mutated on a WorkerThreadPool
 * thread (`.kt` loading reaches user code there), and [BindingLock] is not recursive, so the snapshot a mutation
 * works from is taken once and cannot change underneath it. Attaching twice is a no-op — `pack = packAlias` run twice
 * must not make the property owe the element two references — and detaching answers whether it removed anything, so
 * `prop_container_attach`/`prop_container_detach` count real transitions.
 */
internal class ContainerClaims {
    private var current: List<ContainerClaim> = emptyList()

    fun snapshot(): List<ContainerClaim> = current

    fun attach(claim: ContainerClaim): Boolean = withBindingLock {
        if (current.any { it.owner === claim.owner && it.name == claim.name }) {
            false
        } else {
            current = current + claim
            true
        }
    }

    fun detach(claim: ContainerClaim): Boolean = withBindingLock {
        val left = current.filter { !(it.owner === claim.owner && it.name == claim.name) }
        if (left.size == current.size) false else {
            current = left
            true
        }
    }
}

/** A container whose mutations are owned. [ExportedRefs.reattach] recognises its own by this interface. */
internal interface OwnedContainer {
    val claims: ContainerClaims
}

/**
 * The credential arithmetic every mutating override shares.
 *
 * One credential **per claim**, because two properties naming the same resource owe it two references — the same rule
 * [ExportedRefs.take] follows for a whole-value write, and the same shape the engine's own containers have.
 *
 * **Nothing here may fail silently.** A mutation of an *attached* container that cannot be owned is refused with an
 * [IllegalStateException] rather than being allowed to name an element nobody holds — that is the whole reason the
 * change-time rule exists, so quietly doing nothing would be worse than not having it. The container path is allowed
 * to throw because its only caller is user Kotlin inside a dispatch, which the guard at `KotlinScript.kt:1479` turns
 * into an engine-visible error; the accessor path cannot ([ExportedRefs.take]) because 4.8 gives `Object::set` no
 * exception channel, and answers null instead. A mutation this layer merely *cannot* account for is still an answer
 * plus a counter (`prop_lease_fail`, `prop_write_detached`, `prop_container_unheld`, `prop_take_dead`).
 */
internal object ContainerRefs {
    /** A taken credential and the claim it was taken for, so a refused mutation can give back exactly what it took. */
    internal class Taken(val claim: ContainerClaim, val ticket: Long)

    /** The id a single element owes a reference for — null for a node, a scalar or a null. */
    private fun refCountedId(value: Any?): Long? {
        val candidate = value as? GodotObject ?: return null
        val id = candidate.instanceId
        return if (id != 0L && NodeAccess.isRefCounted(id)) id else null
    }

    /**
     * Whether this element is a `RefCounted` the engine has already freed.
     *
     * [NodeAccess.isRefCounted] is `isClass(id, "RefCounted")`, which answers **false** for a freed object — so
     * [refCountedId] alone cannot tell "a scalar" from "a resource that just died", and the old take silently skipped
     * the second one, leaving the container naming an id whose credential nobody holds. The discriminator is the
     * wrapper's own Kotlin type: only a [RefCounted] can have been reference-counted, and a `Node2D` wrapper is not
     * one, which is what keeps node exports and the dangling-node negatives untouched.
     */
    private fun freed(value: Any?): Boolean {
        val candidate = value as? GodotObject ?: return false
        if (candidate !is RefCounted) return false
        val id = candidate.instanceId
        return id != 0L && !NodeAccess.isRefCounted(id)
    }

    /** Whether any element of this whole-value shape is [freed] — what [ExportedRefs.take] refuses by answer. */
    fun namesFreed(value: Any?): Boolean = when (value) {
        null -> false
        is GodotObject -> freed(value)
        is List<*> -> value.any { freed(it) }
        is Map<*, *> -> value.values.any { freed(it) }
        else -> false
    }

    fun take(claims: List<ContainerClaim>, value: Any?): List<Taken> {
        if (claims.isNotEmpty() && freed(value)) {
            KotlinScriptType.count("prop_take_dead")
            throw IllegalStateException(
                "cannot add a freed RefCounted to an exported container: the element is already gone from the engine, " +
                    "so no reference can be taken for it and the property would name an id nothing holds"
            )
        }
        val id = refCountedId(value) ?: return emptyList()
        val taken = ArrayList<Taken>(claims.size)
        for (claim in claims) {
            val state = ExportedRefs.stateOf(claim.owner)
            if (state == null) {
                KotlinScriptType.count("prop_write_detached")
                continue
            }
            val pointer = RefCountBridge.pointerOf(id)
            if (pointer == null || !RefCountBridge.reference(pointer)) {
                KotlinScriptType.count("prop_lease_fail")
                continue
            }
            val ticket = OwnedRefs.registerIdentity(claim.owner.referenceIdentity, id)
            PropertyRefs.addLease(state, claim.name, ticket)
            KotlinScriptType.count("prop_container_take")
            taken.add(Taken(claim, ticket))
        }
        return taken
    }

    /** The rollback half: give back tickets a refused mutation took. Runs before the collection's own exception. */
    fun giveBack(taken: List<Taken>) {
        for (entry in taken) {
            ExportedRefs.stateOf(entry.claim.owner)?.let {
                PropertyRefs.dropLease(it, entry.claim.name, entry.ticket)
            }
            OwnedRefs.release(entry.ticket)
            KotlinScriptType.count("prop_container_release")
        }
    }

    /**
     * Give back one credential per claim for an element the container has just stopped naming.
     *
     * The ticket is found by the handle id it was taken on, not by position, because a container may name the same
     * resource twice and owes it two references — removing either one gives back exactly one. An element with no
     * ticket is counted rather than ignored: it means the container named something the property never held, which is
     * the detached-incarnation path (`prop_write_detached` at the take) and a defect anywhere else.
     */
    fun give(claims: List<ContainerClaim>, value: Any?) {
        val id = refCountedId(value) ?: return
        for (claim in claims) {
            val state = ExportedRefs.stateOf(claim.owner)
            if (state == null) {
                KotlinScriptType.count("prop_write_detached")
                continue
            }
            val ticket = PropertyRefs.removeLease(state, claim.name, id)
            if (ticket == null) {
                KotlinScriptType.count("prop_container_unheld")
                continue
            }
            OwnedRefs.release(ticket)
            KotlinScriptType.count("prop_container_release")
        }
    }

    /**
     * The bulk-mutation half of [give]: `removeAll`/`retainAll` answer only "something changed", so what was given
     * back is the difference between the two multisets of ids, counted per occurrence.
     */
    fun giveRemoved(claims: List<ContainerClaim>, before: List<Any?>, after: List<Any?>) {
        val left = HashMap<Long, Int>()
        for (item in after) refCountedId(item)?.let { left[it] = (left[it] ?: 0) + 1 }
        for (item in before) {
            val id = refCountedId(item) ?: continue
            val remaining = left[id] ?: 0
            if (remaining > 0) {
                left[id] = remaining - 1
                continue
            }
            give(claims, item)
        }
    }
}

/**
 * A `MutableList` that owns its elements. Storage is the backing list's — nothing is copied, so every alias of it
 * sees the same contents and the same identity — and every mutation the interface can reach runs through the
 * take/mutate/give-back order [ContainerRefs] documents.
 *
 * `equals`/`hashCode`/`toString` are spelled out because Kotlin's `by` delegation does not cover the three members
 * inherited from `Any`, and a list that compared by identity would change what `pack == listOf(a, b)` answers.
 */
internal class OwnedList<E>(
    private val backing: MutableList<E>,
    override val claims: ContainerClaims,
) : MutableList<E> by backing, OwnedContainer {

    override fun add(element: E): Boolean {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, element)
        return try {
            backing.add(element)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
    }

    override fun add(index: Int, element: E) {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, element)
        try {
            backing.add(index, element)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
    }

    override fun addAll(elements: Collection<E>): Boolean = addAllAt(null, elements)

    override fun addAll(index: Int, elements: Collection<E>): Boolean = addAllAt(index, elements)

    private fun addAllAt(index: Int?, elements: Collection<E>): Boolean {
        // A producer may change between traversals, replace the exported property,
        // or name this list (including an overlapping sublist). Resolve it once,
        // before taking claims or letting the backing list shift its own storage.
        val incoming = elements.toList()
        val held = claims.snapshot()
        val taken = ArrayList<ContainerRefs.Taken>(incoming.size)
        return try {
            for (element in incoming) taken.addAll(ContainerRefs.take(held, element))
            if (index == null) backing.addAll(incoming) else backing.addAll(index, incoming)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
    }

    override fun set(index: Int, element: E): E {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, element)
        val previous = try {
            backing.set(index, element)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
        ContainerRefs.give(held, previous)
        return previous
    }

    override fun remove(element: E): Boolean {
        // Equality may identify a different wrapper/engine object, or run author
        // code that replaces the slot or exported property. Retire the actual
        // matched slot and settle the claims that still name this storage.
        val index = backing.indexOf(element)
        if (index < 0) return false
        val removed = backing.removeAt(index)
        ContainerRefs.give(claims.snapshot(), removed)
        return true
    }

    override fun removeAt(index: Int): E {
        val held = claims.snapshot()
        val removed = backing.removeAt(index)
        ContainerRefs.give(held, removed)
        return removed
    }

    override fun clear() {
        val held = claims.snapshot()
        val previous = backing.toList()
        backing.clear()
        previous.forEach { ContainerRefs.give(held, it) }
    }

    override fun removeAll(elements: Collection<E>): Boolean = bulk(elements, retain = false)

    override fun retainAll(elements: Collection<E>): Boolean = bulk(elements, retain = true)

    private fun bulk(elements: Collection<E>, retain: Boolean): Boolean {
        // Preserve the existing backing implementation only for actual storage
        // aliases, including this list and its sublists. An independent owning
        // source can still invoke author equality; settle it through our iterator.
        if (elements is OwnedList<*> && elements.claims === claims) {
            val held = claims.snapshot()
            val before = backing.toList()
            val changed = if (retain) backing.retainAll(elements) else backing.removeAll(elements)
            if (changed) ContainerRefs.giveRemoved(held, before, backing)
            return changed
        }
        // A custom Collection.contains may throw or mutate this list. Remove through
        // the owning iterator so each completed removal settles its reference before
        // the next callback, without rollback or a second multiset reconciliation.
        var changed = false
        val cursor = iterator()
        while (cursor.hasNext()) {
            if (elements.contains(cursor.next()) != retain) {
                cursor.remove()
                changed = true
            }
        }
        return changed
    }

    override fun iterator(): MutableIterator<E> = OwnedIterator(backing.listIterator(), claims)

    override fun listIterator(): MutableListIterator<E> = OwnedIterator(backing.listIterator(), claims)

    override fun listIterator(index: Int): MutableListIterator<E> = OwnedIterator(backing.listIterator(index), claims)

    /** A view is another name for the same storage, so it answers to the same claims. */
    override fun subList(fromIndex: Int, toIndex: Int): MutableList<E> =
        OwnedList(backing.subList(fromIndex, toIndex), claims)

    override fun equals(other: Any?): Boolean = backing == if (other is OwnedList<*>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

/**
 * The iterator half of [OwnedList]: `iterator().remove()`, `listIterator().set()` and `listIterator().add()` are the
 * three mutations the interface reaches without going through the list itself, and `MutableList.sort()` is implemented
 * over `listIterator().set()`, so covering this covers sorting too.
 *
 * Native ArrayList.set does not invalidate its iterator. Read the actual current slot immediately before
 * replacement or removal, since a membership callback may have replaced the value that next/previous returned.
 * Raw iterator movement performs the same structural fail-fast checks and restores its original cursor.
 */
internal class OwnedIterator<E>(
    private val backing: MutableListIterator<E>,
    private val claims: ContainerClaims,
) : MutableListIterator<E> by backing {
    private var hasLast = false
    private var lastWasNext = true

    override fun next(): E {
        val element = backing.next()
        hasLast = true
        lastWasNext = true
        return element
    }

    override fun previous(): E {
        val element = backing.previous()
        hasLast = true
        lastWasNext = false
        return element
    }

    private fun currentElement(): E = if (lastWasNext) {
        val current = backing.previous()
        backing.next()
        current
    } else {
        val current = backing.next()
        backing.previous()
        current
    }

    override fun add(element: E) {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, element)
        try {
            backing.add(element)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
        hasLast = false
    }

    override fun set(element: E) {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, element)
        val previous = try {
            val current = if (hasLast) currentElement() else null
            backing.set(element)
            current
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
        if (hasLast) ContainerRefs.give(held, previous)
    }

    override fun remove() {
        val held = claims.snapshot()
        val had = hasLast
        val removed = if (had) currentElement() else null
        backing.remove()
        hasLast = false
        if (had) ContainerRefs.give(held, removed)
    }

}

/**
 * A `MutableMap` that owns its values. Keys are strings or scalars in every export spelling
 * ([objectExportTypes] closes them), so only the value side is accounted for; the three views are wrapped because
 * `entries`/`keys`/`values` each expose a mutation that changes what the map holds.
 */
internal class OwnedMap<K, V>(
    private val backing: MutableMap<K, V>,
    override val claims: ContainerClaims,
) : MutableMap<K, V> by backing, OwnedContainer {

    override val entries: MutableSet<MutableMap.MutableEntry<K, V>>
        get() = OwnedEntrySet(backing.entries, backing, claims)

    override val keys: MutableSet<K>
        get() = OwnedKeySet(backing.keys, backing, claims)

    override val values: MutableCollection<V>
        get() = OwnedValues(backing.values, backing, claims)

    override fun put(key: K, value: V): V? {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, value)
        val previous = try {
            backing.put(key, value)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
        ContainerRefs.give(held, previous)
        return previous
    }

    override fun remove(key: K): V? {
        val held = claims.snapshot()
        val previous = backing.remove(key)
        ContainerRefs.give(held, previous)
        return previous
    }

    override fun clear() {
        val held = claims.snapshot()
        val previous = backing.values.toList()
        backing.clear()
        previous.forEach { ContainerRefs.give(held, it) }
    }

    override fun putAll(from: Map<out K, V>) {
        if (from.isEmpty()) return
        // Source entries may run author code or fail during traversal. Commit each
        // entry through the owning write exactly once, like Native MutableMap.putAll.
        // This retains completed writes on failure and never rolls their tickets back.
        for ((key, value) in from) put(key, value)
    }

    override fun equals(other: Any?): Boolean = backing == if (other is OwnedMap<*, *>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

/** Settle each completed view removal before calling author membership code again. */
private fun <E> bulkOwnedView(cursor: MutableIterator<E>, elements: Collection<E>, retain: Boolean): Boolean {
    var changed = false
    while (cursor.hasNext()) {
        if (elements.contains(cursor.next()) != retain) {
            cursor.remove()
            changed = true
        }
    }
    return changed
}

/** `entries` as a mutating surface: `setValue` on an entry, `remove` on the set, `remove` on its iterator. */
internal class OwnedEntrySet<K, V>(
    private val backing: MutableSet<MutableMap.MutableEntry<K, V>>,
    private val map: MutableMap<K, V>,
    private val claims: ContainerClaims,
) : MutableSet<MutableMap.MutableEntry<K, V>> by backing {

    override fun iterator(): MutableIterator<MutableMap.MutableEntry<K, V>> =
        OwnedEntryIterator(backing.iterator(), claims)

    override fun removeAll(elements: Collection<MutableMap.MutableEntry<K, V>>): Boolean =
        bulkOwnedView(iterator(), elements, retain = false)

    override fun retainAll(elements: Collection<MutableMap.MutableEntry<K, V>>): Boolean =
        bulkOwnedView(iterator(), elements, retain = true)

    override fun remove(element: MutableMap.MutableEntry<K, V>): Boolean {
        val current = backing.firstOrNull { it.key == element.key } ?: return false
        if (current.value != element.value) return false
        // Compare in the original order, then capture the live value: the
        // query getter may have replaced it without invalidating EntryRef.
        val value = current.value
        val removed = backing.remove(current)
        // Author getters may detach this view by replacing its exported map.
        if (removed) ContainerRefs.give(claims.snapshot(), value)
        return removed
    }

    override fun clear() {
        val held = claims.snapshot()
        val previous = map.values.toList()
        backing.clear()
        previous.forEach { ContainerRefs.give(held, it) }
    }

    override fun equals(other: Any?): Boolean =
        backing == if (other is OwnedEntrySet<*, *>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

/** One entry, so `entry.setValue(v)` — the only mutation `MutableEntry` declares — is owned like `put`. */
internal class OwnedEntry<K, V>(
    private val backing: MutableMap.MutableEntry<K, V>,
    private val claims: ContainerClaims,
) : MutableMap.MutableEntry<K, V> by backing {

    override fun setValue(newValue: V): V {
        val held = claims.snapshot()
        val taken = ContainerRefs.take(held, newValue)
        val previous = try {
            backing.setValue(newValue)
        } catch (failure: Throwable) {
            ContainerRefs.giveBack(taken)
            throw failure
        }
        ContainerRefs.give(held, previous)
        return previous
    }

    override fun equals(other: Any?): Boolean = backing == if (other is OwnedEntry<*, *>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

internal class OwnedEntryIterator<K, V>(
    private val backing: MutableIterator<MutableMap.MutableEntry<K, V>>,
    private val claims: ContainerClaims,
) : MutableIterator<MutableMap.MutableEntry<K, V>> {
    private var last: MutableMap.MutableEntry<K, V>? = null

    override fun hasNext(): Boolean = backing.hasNext()

    override fun next(): MutableMap.MutableEntry<K, V> {
        val entry = backing.next()
        last = entry
        return OwnedEntry(entry, claims)
    }

    override fun remove() {
        // The value is read before the removal, not after: an entry the backing iterator has just retired is not
        // something this code may keep dereferencing.
        val value = last?.value
        val had = last != null
        backing.remove()
        last = null
        if (had) ContainerRefs.give(claims.snapshot(), value)
    }
}

/** `keys` as a mutating surface: removing a key removes the mapping, so the value it held is given back. */
internal class OwnedKeySet<K, V>(
    private val backing: MutableSet<K>,
    private val map: MutableMap<K, V>,
    private val claims: ContainerClaims,
) : MutableSet<K> by backing {

    override fun iterator(): MutableIterator<K> = OwnedKeyIterator(map.entries.iterator(), claims)

    override fun removeAll(elements: Collection<K>): Boolean =
        bulkOwnedView(iterator(), elements, retain = false)

    override fun retainAll(elements: Collection<K>): Boolean =
        bulkOwnedView(iterator(), elements, retain = true)

    override fun remove(element: K): Boolean {
        val held = claims.snapshot()
        val value = map[element]
        val removed = backing.remove(element)
        if (removed) ContainerRefs.give(held, value)
        return removed
    }

    override fun clear() {
        val held = claims.snapshot()
        val previous = map.values.toList()
        backing.clear()
        previous.forEach { ContainerRefs.give(held, it) }
    }

    override fun equals(other: Any?): Boolean = backing == if (other is OwnedKeySet<*, *>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

internal class OwnedKeyIterator<K, V>(
    private val backing: MutableIterator<MutableMap.MutableEntry<K, V>>,
    private val claims: ContainerClaims,
) : MutableIterator<K> {
    private var last: MutableMap.MutableEntry<K, V>? = null

    override fun hasNext(): Boolean = backing.hasNext()

    override fun next(): K {
        val entry = backing.next()
        last = entry
        return entry.key
    }

    override fun remove() {
        // An existing key can receive a new value without invalidating the iterator.
        // EntryRef reads the current slot and retains the backing map's fail-fast check.
        val entry = last
        val value = entry?.value
        backing.remove()
        last = null
        if (entry != null) ContainerRefs.give(claims.snapshot(), value)
    }
}

/** `values` as a mutating surface: removing a value removes one mapping that held it. */
internal class OwnedValues<K, V>(
    private val backing: MutableCollection<V>,
    private val map: MutableMap<K, V>,
    private val claims: ContainerClaims,
) : MutableCollection<V> by backing {

    override fun iterator(): MutableIterator<V> = OwnedValueIterator(map.entries.iterator(), claims)

    override fun removeAll(elements: Collection<V>): Boolean =
        bulkOwnedView(iterator(), elements, retain = false)

    override fun retainAll(elements: Collection<V>): Boolean =
        bulkOwnedView(iterator(), elements, retain = true)

    override fun remove(element: V): Boolean {
        // Native HashMap values.remove searches in reverse insertion order.
        // Copy keys rather than EntryRefs: equality may replace a live value or
        // detach this map, and the released object must be the actual removal.
        for (key in map.keys.toList().asReversed()) {
            if (!map.containsKey(key) || map[key] != element) continue
            val removed = map.remove(key)
            ContainerRefs.give(claims.snapshot(), removed)
            return true
        }
        return false
    }

    override fun clear() {
        val held = claims.snapshot()
        val previous = map.values.toList()
        backing.clear()
        previous.forEach { ContainerRefs.give(held, it) }
    }

    override fun equals(other: Any?): Boolean = backing == if (other is OwnedValues<*, *>) other.backing else other

    override fun hashCode(): Int = backing.hashCode()

    override fun toString(): String = backing.toString()
}

internal class OwnedValueIterator<K, V>(
    private val backing: MutableIterator<MutableMap.MutableEntry<K, V>>,
    private val claims: ContainerClaims,
) : MutableIterator<V> {
    private var last: MutableMap.MutableEntry<K, V>? = null

    override fun hasNext(): Boolean = backing.hasNext()

    override fun next(): V {
        val entry = backing.next()
        last = entry
        return entry.value
    }

    override fun remove() {
        val entry = last
        val value = entry?.value
        backing.remove()
        last = null
        if (entry != null) ContainerRefs.give(claims.snapshot(), value)
    }
}
