// User script compiled by Kotlin/Native and read by the build-time table generator.
// This one is the object- and container-typed `@Export` surface: every declared Kotlin type here is what the
// generator derives the engine metadata from, and `test-project/scene/export_probe.gd` compares that metadata
// against a GDScript twin of the same shape in the same scene.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.Signal

class ExportHolder : Node2D() {
    @Export var label: String = "exportholder"

    @Export var count: Long = 4

    @Export var ratio: Double = 0.5

    @Export var armed: Boolean = true

    @Export var target: Node2D? = null

    @Export var anchor: Node? = null

    @Export var style: RefCounted? = null

    @Export var queue: List<Long> = listOf()

    @Export var rates: Map<String, Double> = mapOf()

    @Export var allies: List<Node2D> = listOf()

    @Export var pack: List<RefCounted> = listOf()

    @Export var buddies: Map<String, Node> = mapOf()

    @Export var styles: Map<String, RefCounted> = mapOf()

    var hits = 0L
    var calls = 0L

    @Signal fun joined(amount: Long) {
        emitSignal(::joined, amount)
    }

    fun kotlin_hit(amount: Long) {
        hits += amount
        calls++
    }

    fun kotlin_target_id(): Long = target?.instanceId ?: 0L

    fun kotlin_anchor_id(): Long = anchor?.instanceId ?: 0L

    fun kotlin_style_id(): Long = style?.instanceId ?: 0L

    fun kotlin_style_refs(): Long = style?.referenceCount ?: -1L

    fun kotlin_queue_size(): Long = queue.size.toLong()

    fun kotlin_queue_sum(): Long {
        var total = 0L
        for (value in queue) total += value
        return total
    }

    fun kotlin_rates_size(): Long = rates.size.toLong()

    fun kotlin_rates_sum(): Double {
        var total = 0.0
        for (value in rates.values) total += value
        return total
    }

    fun kotlin_allies_text(): String {
        var out = ""
        for (node in allies) out = out + "-" + node.instanceId
        return if (out.isEmpty()) "none" else out.substring(1)
    }

    fun kotlin_buddies_text(): String {
        var out = ""
        for ((key, value) in buddies) out = out + "-" + key + ":" + value.instanceId
        return if (out.isEmpty()) "none" else out.substring(1)
    }

    fun kotlin_pack_text(): String {
        var out = ""
        for (item in pack) out = out + "-" + item.instanceId + "/" + item.referenceCount
        return if (out.isEmpty()) "none" else out.substring(1)
    }

    fun kotlin_styles_text(): String {
        var out = ""
        for ((key, value) in styles) out = out + "-" + key + ":" + value.instanceId + "/" + value.referenceCount
        return if (out.isEmpty()) "none" else out.substring(1)
    }

    // The Kotlin-side assignment path: `style = fresh` reaches the accessor the build-time generator appends to the
    // declaration, so the property takes its own reference at the instant of the write and `fresh.release()` gives
    // back only the *creation* credential. This used to be the dangling-wrapper negative — the field named an object
    // nothing held — and it is a positive now, which is the whole content of the write-time ownership fix.
    fun kotlin_hold_style_direct(): Long {
        val fresh = Godot.instantiateRef("LabelSettings", this)
        val id = fresh.instanceId
        style = fresh
        fresh.release()
        return id
    }

    fun kotlin_keep_style_direct(): Long {
        val fresh = Godot.instantiateRef("LabelSettings", this)
        val id = fresh.instanceId
        style = fresh
        return id
    }

    // --- P0-2: the Kotlin-side write path -------------------------------------------------------------------------
    //
    // Every method below is an ordinary field write — the same statement a game would write. The accessor the
    // generator appends to the declaration makes it owned *at the write*, so the reference comes back the moment the
    // field stops naming it and not when the dispatch unwinds. A container element changed through a retained alias
    // runs no accessor at all, and that half is owned inside the container itself — `godot.binding.OwnedContainers`,
    // which the build-time rewrite puts in place of the mutable factory spellings — which is what the w7-w13 methods
    // below measure. `PropertyRefs.reconcile` at the dispatch boundary and `ExportedRefs.settle` on a container read
    // are the two defence lines behind both, and on a source the generator compiled they should have nothing to
    // repair: both counters staying at zero is the assertion that says so.
    // `export_probe.gd` case groups k and w measure it, and the *liveness* of the resource rather than its reference
    // count read from GDScript, because that count also carries the Variant which read it.

    /** The old value's id, so the driver can name what was replaced without a second call. */
    fun kotlin_clear_style(): Long {
        val previous = style?.instanceId ?: 0L
        style = null
        return previous
    }

    fun kotlin_swap_style(other: RefCounted): Long {
        val previous = style?.instanceId ?: 0L
        style = other
        return previous
    }

    /** Whole-container replacement: the list the field names after this is a different list object. */
    fun kotlin_set_pack(items: List<RefCounted>): Long {
        val previous = pack.size.toLong()
        pack = items
        return previous
    }

    fun kotlin_set_styles(values: Map<String, RefCounted>): Long {
        val previous = styles.size.toLong()
        styles = values
        return previous
    }

    // The mutable-alias path, which is the harder half: the field keeps naming the *same* list object across calls
    // and the elements change underneath it, so no setter ever runs. Ownership of that change lives in the container
    // itself — `godot.binding.OwnedContainers`, which the build-time rewrite puts in place of `mutableListOf` /
    // `mutableMapOf` — so nothing below reads the exported property. What these methods return comes from the alias,
    // which is the same storage the property names; reading the property back would only hide whether the mutation or
    // the read did the work.
    private var packAlias: MutableList<RefCounted> = mutableListOf()
    private var stylesAlias: MutableMap<String, RefCounted> = mutableMapOf()
    private var putAllIncomingAlias: MutableMap<String, RefCounted> = mutableMapOf()
    private var entryReplacementAlias: MutableMap<String, RefCounted> = mutableMapOf()

    fun kotlin_pack_begin(): Long {
        packAlias = mutableListOf()
        pack = packAlias
        return packAlias.size.toLong()
    }

    fun kotlin_pack_add(other: RefCounted): Long {
        packAlias.add(other)
        return packAlias.size.toLong()
    }

    fun kotlin_pack_remove_last(): Long {
        if (packAlias.isNotEmpty()) packAlias.removeAt(packAlias.size - 1)
        return packAlias.size.toLong()
    }

    fun kotlin_styles_begin(): Long {
        stylesAlias = mutableMapOf()
        styles = stylesAlias
        return stylesAlias.size.toLong()
    }

    fun kotlin_styles_put(key: String, other: RefCounted): Long {
        stylesAlias[key] = other
        return stylesAlias.size.toLong()
    }

    fun kotlin_styles_remove(key: String): Long {
        stylesAlias.remove(key)
        return stylesAlias.size.toLong()
    }

    /**
     * A closure that clears the field, connected to this instance's own `joined` signal.
     *
     * The second entry point into user code: a signal handler is not a `siCall`, so its write has to be owned by the
     * accessor like any other — and [kotlin_write_nested] emits this signal from inside a method of its own, which is
     * what makes the nesting visible instead of inferred.
     */
    fun kotlin_connect_clear_style(): Long =
        Godot.connect(this, "joined", this) { amount ->
            if (amount > 0L) style = null
        }

    // The sanctioned guard: a wrapper can ask whether its id is still addressable before reading through it, so a
    // field left pointing at a dead object answers instead of raising through the call boundary.
    fun kotlin_style_refs_safe(): Long {
        val found = style
        if (found == null) return -1
        if (!found.isAlive) return 0
        return found.referenceCount
    }

    // --- P0-2 write-time ownership, observed *inside* the method that writes --------------------------------------
    //
    // The shape of every method here is deliberate: write, drop the credential that created the value, and then look
    // at the resource — all before control returns to the engine. A driver that only inspects after `call()` answers
    // cannot tell "the lease was taken at the write" from "the lease was taken when the dispatch unwound", and only
    // the first of those is the contract; the returned text is the observation, one space-separated cell per fact,
    // which `export_probe.gd` case group w reads with the same `_value`/`_text` helpers it uses for the ledger.
    //
    // Counts are safe to read here and not from GDScript: `referenceCount` is a ptrcall on the id and takes no
    // reference of its own, while a GDScript read carries the Variant that read it. Liveness is `isAlive`, which is
    // `is_instance_id_valid` — the only question worth asking about an object that may already be gone.

    /** w1 — clear the field and report the replaced resource before and after, in this frame. */
    fun kotlin_write_clear_observed(): String {
        val previous = style ?: return "none"
        val id = previous.instanceId
        val before = previous.referenceCount
        style = null
        val alive = previous.isAlive
        val after = if (alive) previous.referenceCount else -1L
        val field = style
        return "id=$id before=$before alive=$alive after=$after field=" + (field?.instanceId ?: 0L)
    }

    /**
     * w2 — replace the field with a resource this method created, give the creation credential back *here*, and then
     * use the field. The old value's liveness after the write is the other half of the observation: it dies at the
     * assignment when nothing else holds it, and survives it when the caller does.
     */
    fun kotlin_write_swap_observed(): String {
        val previous = style
        val previousId = previous?.instanceId ?: 0L
        val fresh = Godot.instantiateRef("LabelSettings", this)
        val id = fresh.instanceId
        val created = fresh.referenceCount
        style = fresh
        // `release()` answers whether the object *died* here, not whether the credential was given back: it is
        // `unreference()`'s own answer. False with the field still alive is the success shape.
        val died = fresh.release()
        val held = style
        val alive = held != null && held.isAlive
        val refs = if (alive) held.referenceCount else -1L
        return "id=$id created=$created died=$died alive=$alive refs=$refs " +
            "prev=$previousId prevAlive=" + (previous?.isAlive ?: false)
    }

    /**
     * w2b — re-assign the field to the resource it already names, with nothing outside the property holding it.
     *
     * This is the case that makes the order load-bearing rather than a convention: take-then-release takes the count
     * 1→2 and back 2→1, so the resource never reaches zero; release-then-take takes it 1→0, the object dies, and the
     * take that follows is a `prop_lease_fail` on an id ObjectDB has already retired.
     */
    fun kotlin_write_self_assign(): String {
        val current = style ?: return "none"
        val id = current.instanceId
        val before = current.referenceCount
        style = current
        val held = style
        val alive = held != null && held.isAlive
        return "id=$id before=$before alive=$alive refs=" + (if (alive) held.referenceCount else -1L)
    }

    /**
     * w3 — the mutable-alias cycle end to end inside one call, with **no read of the exported property anywhere**:
     * add through the retained alias (no setter runs, no getter runs), look at the resource, give the creation
     * credential back, look again, then remove through the alias and look a third time. The resource is born and dies
     * between the two without the method ever returning, and the only thing that can hold it across the middle is the
     * container taking its own reference inside `add`.
     *
     * The previous shape of this method read `pack.size` after each mutation, which made the *getter* settle the
     * tickets and so topped up the reference the test then measured — a legal ordering it could not fail on. This one
     * cannot pass unless ownership is taken at the change.
     */
    fun kotlin_write_pack_cycle(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        val created = fresh.referenceCount
        packAlias.add(fresh)
        val added = fresh.referenceCount
        val died = fresh.release()
        val heldAlive = fresh.isAlive
        val held = if (heldAlive) fresh.referenceCount else -1L
        packAlias.removeAt(packAlias.size - 1)
        return "id=$id created=$created added=$added died=$died heldAlive=$heldAlive held=$held " +
            "dead=" + !fresh.isAlive
    }

    /** w3's map twin: the keys are strings and owe nothing, the values are the whole question. */
    fun kotlin_write_styles_cycle(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        val created = fresh.referenceCount
        stylesAlias["w"] = fresh
        val added = fresh.referenceCount
        val died = fresh.release()
        val heldAlive = fresh.isAlive
        val held = if (heldAlive) fresh.referenceCount else -1L
        stylesAlias.remove("w")
        return "id=$id created=$created added=$added died=$died heldAlive=$heldAlive held=$held " +
            "dead=" + !fresh.isAlive
    }

    /**
     * w7 — the case the reviewer named: add through the alias, give the creation credential back, and **return**.
     * Nothing else in the process holds the resource, so if the container did not take a reference at the `add` the
     * element is already dead when the method ends and no later read of the property can bring it back. The driver
     * waits two frames and asks ObjectDB, which is the only question that matters.
     */
    fun kotlin_write_alias_keep(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        val created = fresh.referenceCount
        packAlias.add(fresh)
        val added = fresh.referenceCount
        val died = fresh.release()
        return "id=$id created=$created added=$added died=$died alive=" + fresh.isAlive
    }

    /** w7's map twin, same ordering, same reason. */
    fun kotlin_write_alias_keep_map(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        val created = fresh.referenceCount
        stylesAlias["k"] = fresh
        val added = fresh.referenceCount
        val died = fresh.release()
        return "id=$id created=$created added=$added died=$died alive=" + fresh.isAlive
    }

    /**
     * w8 — `iterator().remove()`, the mutation the interface reaches without going through the list. The view shares
     * the parent's claims, so the credential comes back at the removal and not at some later read.
     */
    fun kotlin_write_alias_iterator(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        packAlias.add(fresh)
        val died = fresh.release()
        val held = fresh.isAlive
        val iterator = packAlias.iterator()
        while (iterator.hasNext()) {
            if (iterator.next().instanceId == id) iterator.remove()
        }
        return "id=$id died=$died held=$held dead=" + !fresh.isAlive
    }

    /** w9 — `subList(…).clear()`: a view of a view, over the same storage and the same claims. */
    fun kotlin_write_alias_sublist(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        packAlias.add(fresh)
        val died = fresh.release()
        val held = fresh.isAlive
        packAlias.subList(0, packAlias.size).clear()
        return "id=$id died=$died held=$held dead=" + !fresh.isAlive
    }

    /**
     * w10 — `MutableEntry.setValue`, the one mutation `entries` exposes. It is also the ordering test on the map side:
     * the new value's credential is taken before the old one is given back, so `setValue` over a map that holds only
     * the old resource cannot spend a moment with it unheld.
     */
    fun kotlin_write_alias_entry(): String {
        val first = Godot.instantiateRef("Gradient", this)
        val second = Godot.instantiateRef("Gradient", this)
        val firstId = first.instanceId
        val secondId = second.instanceId
        stylesAlias["e"] = first
        val firstDied = first.release()
        val firstHeld = first.isAlive
        for (entry in stylesAlias.entries) entry.setValue(second)
        val firstDead = !first.isAlive
        val secondAlive = second.isAlive
        val secondBefore = if (secondAlive) second.referenceCount else -1L
        val secondDied = second.release()
        val secondHeld = second.isAlive
        stylesAlias.remove("e")
        return "first=$firstId second=$secondId firstDied=$firstDied firstHeld=$firstHeld firstDead=$firstDead " +
            "secondAlive=$secondAlive secondBefore=$secondBefore secondDied=$secondDied secondHeld=$secondHeld " +
            "secondDead=" + !second.isAlive
    }

    /**
     * w11 — the three map views as mutating surfaces: `putAll` takes a credential per incoming value and gives one
     * back per value it replaced, `keys.remove` gives back the mapping's value, `values.remove` gives back one
     * occurrence of the element.
     */
    fun kotlin_write_alias_views(): String {
        val first = Godot.instantiateRef("Gradient", this)
        val second = Godot.instantiateRef("Gradient", this)
        val firstId = first.instanceId
        val secondId = second.instanceId
        stylesAlias.putAll(mapOf("x" to first, "y" to second))
        val firstDied = first.release()
        val secondDied = second.release()
        val bothHeld = first.isAlive && second.isAlive
        stylesAlias.keys.remove("x")
        val firstDead = !first.isAlive
        val secondAlive = second.isAlive
        stylesAlias.values.remove(second)
        return "first=$firstId second=$secondId firstDied=$firstDied secondDied=$secondDied bothHeld=$bothHeld " +
            "firstDead=$firstDead secondAlive=$secondAlive secondDead=" + !second.isAlive
    }

    /**
     * w12 — the bulk list mutations: `set` (take-then-give-back over the slot), `addAll` (one credential per element
     * of the incoming collection) and `clear` (every credential the list still owed, at the clear).
     */
    fun kotlin_write_alias_bulk(): String {
        val one = Godot.instantiateRef("Gradient", this)
        val two = Godot.instantiateRef("Gradient", this)
        val three = Godot.instantiateRef("Gradient", this)
        val oneId = one.instanceId
        packAlias.add(one)
        val oneDied = one.release()
        val oneHeld = one.isAlive
        packAlias.set(0, two)
        val oneDead = !one.isAlive
        val twoDied = two.release()
        val twoHeld = two.isAlive
        packAlias.addAll(listOf(three))
        val threeDied = three.release()
        val threeHeld = three.isAlive
        packAlias.clear()
        return "one=$oneId oneDied=$oneDied oneHeld=$oneHeld oneDead=$oneDead twoDied=$twoDied twoHeld=$twoHeld " +
            "threeDied=$threeDied threeHeld=$threeHeld twoDead=" + !two.isAlive + " threeDead=" + !three.isAlive
    }

    /**
     * w13 — the other half of the claim: a container the property has *stopped* naming is inert again. `pack = listOf()`
     * replaces the field with a read-only list, which detaches this property's claim from the alias the method still
     * holds, so the `add` that follows takes no credential and the resource dies at `release()` — the correct answer,
     * because nothing in the object graph names it any more. Without the detach the alias would keep holding
     * references for a property that no longer contains them, which is a leak nothing reclaims until the instance dies.
     */
    fun kotlin_write_alias_detach(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        pack = listOf()
        packAlias.add(fresh)
        val added = fresh.referenceCount
        val died = fresh.release()
        val dead = !fresh.isAlive
        packAlias = mutableListOf()
        pack = packAlias
        return "id=$id added=$added died=$died dead=$dead"
    }

    /**
     * w4 — a nested dispatch that writes. Emitting `joined` runs the closure `kotlin_connect_clear_style` connected,
     * which clears the field from inside this method's own frame: the inner write has to release the lease the outer
     * write took, and the outer frame has to see that when it looks again rather than trusting what it installed.
     */
    fun kotlin_write_nested(): String {
        val fresh = Godot.instantiateRef("LabelSettings", this)
        val id = fresh.instanceId
        style = fresh
        val died = fresh.release()
        val before = fresh.isAlive
        joined(7L)
        val after = fresh.isAlive
        val field = style
        return "id=$id died=$died before=$before after=$after field=" + (field?.instanceId ?: 0L)
    }

    /**
     * w5 — the throwing path. The write is complete and the credential already given back when this raises, so the
     * lease has to survive the unwind out of user code: [godot.binding.userBoundary] catches it, the dispatch still
     * runs its boundary pass, and the field still names a live resource afterwards.
     */
    fun kotlin_write_then_fail(): Long {
        val fresh = Godot.instantiateRef("LabelSettings", this)
        style = fresh
        fresh.release()
        error("deliberate throw after a write")
    }

    /**
     * w12b — `set` over a slot with the resource that is *already* in it, with the container the only holder. This is
     * what makes the order inside a mutation load-bearing rather than a convention: take-then-give-back takes the count
     * 1→2 and back 2→1, so the element never reaches zero; give-then-take takes it 1→0, the element dies, and the take
     * that follows is a `prop_lease_fail` on an id ObjectDB has already retired. The map's `setValue` has the same shape
     * for the same reason, which is why w10b below is its twin.
     */
    fun kotlin_write_alias_self_set(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        packAlias.add(fresh)
        val died = fresh.release()
        val before = fresh.referenceCount
        packAlias.set(0, fresh)
        val alive = fresh.isAlive
        return "id=$id died=$died before=$before alive=$alive refs=" + (if (alive) fresh.referenceCount else -1L)
    }

    /** w12b's map twin: `entry.setValue` over the value the entry already holds. */
    fun kotlin_write_alias_self_entry(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        stylesAlias["s"] = fresh
        val died = fresh.release()
        val before = fresh.referenceCount
        for (entry in stylesAlias.entries) entry.setValue(fresh)
        val alive = fresh.isAlive
        return "id=$id died=$died before=$before alive=$alive refs=" + (if (alive) fresh.referenceCount else -1L)
    }

    /**
     * w15 — **object identity across the write**, which is the assertion that decides whether the property and the
     * author's own variable name one container or two.
     *
     * A wrapper installed *beside* the author's list fails all three of these while still passing every ledger count:
     * the wrapper delegates to the same storage, so the contents agree and the reference arithmetic agrees, and only
     * `===` can tell that `packAlias.add(x)` is now mutating something the property is not. That is why this method
     * exists rather than another counter. `again` is the second `pack = packAlias`, which must not detach and
     * re-attach into a different object either.
     */
    fun kotlin_alias_identity(): String {
        packAlias = mutableListOf()
        pack = packAlias
        stylesAlias = mutableMapOf()
        styles = stylesAlias
        val listSame = pack === packAlias
        val mapSame = styles === stylesAlias
        pack = packAlias
        val againSame = pack === packAlias
        val fresh = Godot.instantiateRef("Gradient", this)
        val freshId = fresh.instanceId
        packAlias.add(fresh)
        val throughAlias = pack.size.toLong()
        val died = fresh.release()
        val alive = fresh.isAlive
        return "id=$freshId listSame=$listSame mapSame=$mapSame againSame=$againSame throughAlias=$throughAlias " +
            "died=$died alive=$alive"
    }

    /**
     * w16 — a container mutation whose element is an **already-freed** `RefCounted`.
     *
     * `NodeAccess.isRefCounted(id)` is `isClass(id, "RefCounted")`, which answers false for a freed object, so the
     * element type is the only thing that can tell "a scalar" from "a resource that just died" — and the old take
     * answered null for both, adding the dead id with no credential and no counter. The refusal is an exception here
     * because the only caller is user Kotlin inside a dispatch, which `userBoundary` turns into an engine-visible
     * error; the accessor path cannot throw (4.8 gives `Object::set` no exception channel) and answers instead, which
     * is w17. Both have to leave the state they found: size, the live element and its credential.
     */
    fun kotlin_alias_add_dead(): String {
        packAlias = mutableListOf()
        pack = packAlias
        val live = Godot.instantiateRef("Gradient", this)
        val liveId = live.instanceId
        packAlias.add(live)
        val liveDied = live.release()
        val dead = Godot.instantiateRef("Gradient", this)
        val deadId = dead.instanceId
        val deadDied = dead.release()
        val refused = try {
            packAlias.add(dead)
            "no"
        } catch (expected: IllegalStateException) {
            "yes"
        }
        val size = packAlias.size.toLong()
        val liveAlive = live.isAlive
        return "deadId=$deadId liveId=$liveId deadDied=$deadDied liveDied=$liveDied refused=$refused size=$size " +
            "liveAlive=$liveAlive liveRefs=" + (if (liveAlive) live.referenceCount else -1L)
    }

    /**
     * w17 — the same refusal on the **accessor** channel, where the answer is a null from `take` and the setter
     * returns before touching anything.
     *
     * This is the "refuse before the dangerous binding happens" half: the field keeps the value it had, the previous
     * tickets stay installed, and the previous container keeps its claim — so the live element is still held and still
     * alive afterwards. Nothing is installed and then repaired by a later read.
     */
    fun kotlin_write_dead_value(): String {
        packAlias = mutableListOf()
        pack = packAlias
        val live = Godot.instantiateRef("Gradient", this)
        val liveId = live.instanceId
        packAlias.add(live)
        val liveDied = live.release()
        val before = pack.size.toLong()
        val dead = Godot.instantiateRef("Gradient", this)
        val deadId = dead.instanceId
        val deadDied = dead.release()
        pack = listOf(dead)
        val after = pack.size.toLong()
        val same = pack === packAlias
        val liveAlive = live.isAlive
        return "deadId=$deadId liveId=$liveId deadDied=$deadDied liveDied=$liveDied before=$before after=$after " +
            "same=$same liveAlive=$liveAlive liveRefs=" + (if (liveAlive) live.referenceCount else -1L)
    }

    /**
     * w18 — a **generic** helper mutates the container the property names.
     *
     * The positive control for the qualified-name hole: [tmpAppendGeneric] and [tmpPutGeneric] are ordinary Kotlin the
     * ownership pass neither rewrites nor refuses, because their element type is `T` and nothing at their declaration
     * says a `RefCounted` is involved. They still take the credential, for the reason the whole design rests on: an
     * `OwnedList` *is* a `MutableList`, so `xs as MutableList<T>` reaches the hooks instead of escaping them. What the
     * pass does refuse is a generic helper that *creates* the container — `fun <T> raw(): MutableList<T> =
     * mutableListOf<T>()` answers a raw `ArrayList`, and the same cast then mutates it with nothing owning the change
     * (`dev.py`'s `refused-generic-helper-answer` and `refused-qualified-own-listof` are that refusal, measured).
     */
    fun kotlin_generic_alias_add(): String {
        packAlias = mutableListOf()
        pack = packAlias
        stylesAlias = mutableMapOf()
        styles = stylesAlias
        val fresh = Godot.instantiateRef("Gradient", this)
        val freshId = fresh.instanceId
        tmpAppendGeneric(pack, fresh)
        val died = fresh.release()
        val second = Godot.instantiateRef("Gradient", this)
        val secondId = second.instanceId
        tmpPutGeneric(styles, "generic", second)
        val secondDied = second.release()
        val listSame = pack === packAlias
        val mapSame = styles === stylesAlias
        val alive = fresh.isAlive
        val mapAlive = second.isAlive
        return "id=$freshId mapId=$secondId died=$died mapDied=$secondDied listSame=$listSame mapSame=$mapSame " +
            "size=${pack.size} mapSize=${styles.size} alive=$alive mapAlive=$mapAlive " +
            "refs=" + (if (alive) fresh.referenceCount else -1L) +
            " mapRefs=" + (if (mapAlive) second.referenceCount else -1L)
    }

    /**
     * w19 — the value installed is the value of the **whole** right-hand side, and the suffix it carries here is one of
     * the two that answer their receiver.
     *
     * This round's wrong-accept was `pack = mutableListOf<RefCounted>() + tmpRawTail<RefCounted>()`: the call the
     * expression starts with *is* an owning container, and `plus` copies its elements into a fresh raw one, so the
     * element added afterwards had nothing to take its reference and died at the caller's own `release()`. Proving the
     * first call proved nothing about the value installed, and that write is refused at its line now
     * (`refused-expression-tail-plus`). The shape here is the one the refusal's own remedy names, written the way an
     * author writes it — the suffix on a continuation line, which Kotlin reads as the same expression. `.also` answers
     * its receiver, so the object installed is the object the rewrite made owning: `first` gets its lease at the
     * install, and `second` — added through [tmpAppendGeneric] *after* the install — gets its at the change.
     */
    fun kotlin_expression_also_add(): String {
        val first = Godot.instantiateRef("Gradient", this)
        val firstId = first.instanceId
        pack = mutableListOf<RefCounted>()
            .also { it.add(first) }
        val firstDied = first.release()
        val second = Godot.instantiateRef("Gradient", this)
        val secondId = second.instanceId
        tmpAppendGeneric(pack, second)
        val secondDied = second.release()
        val alive = first.isAlive
        val secondAlive = second.isAlive
        return "id=$firstId secondId=$secondId died=$firstDied secondDied=$secondDied alive=$alive " +
            "secondAlive=$secondAlive size=${pack.size} " +
            "refs=" + (if (alive) first.referenceCount else -1L) +
            " secondRefs=" + (if (secondAlive) second.referenceCount else -1L)
    }

    /**
     * w19's cleanup: give the two credentials back through the container the property names.
     *
     * [kotlin_pack_remove_last] removes through [packAlias], which is w13/w18's retained alias — w19 installs a
     * container nobody else holds a `var` for, so the removal goes through [tmpClearGeneric] instead. That helper is
     * ordinary Kotlin the ownership pass does not touch, and it reaches the hooks for the reason w18 rests on: the
     * object is an `OwnedList`, which *is* a `MutableList`.
     */
    fun kotlin_expression_also_clear(): Long {
        tmpClearGeneric(pack)
        return pack.size.toLong()
    }

    /**
     * w20 — the container a **fresh** instance is seeded with, changed through the generic helper.
     *
     * The generated state constructor assigns every writable export its declared default, and it assigns it through the
     * property's own accessor, so the seeding *is* a write. Seeding the declared `listOf()` therefore installed a raw
     * `ArrayList` over the owning container the source rewrite had already put in the field: nothing owned the
     * replacement, the first change through the property took no credential, and the element died at its caller's own
     * `release()`. Measured rather than assumed — `logs/qoder-parity/c3-raw-site-attribution.log` attributes every one
     * of the 24 `prop_container_raw` counts of that run to this one seeding line and to nothing else.
     *
     * The seed is an owning container now (`seedLiteral` in `binding/script-tables.gradle.kts`), which is what makes the
     * credential below taken at the change, on an instance that has done nothing else to [pack]. The driver therefore
     * constructs its own host inside the measured window: this method has to be the first thing that touches the field.
     */
    fun kotlin_seed_take(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val freshId = fresh.instanceId
        tmpAppendGeneric(pack, fresh)
        val died = fresh.release()
        val alive = fresh.isAlive
        return "id=$freshId died=$died alive=$alive size=${pack.size} " +
            "refs=" + (if (alive) fresh.referenceCount else -1L)
    }

    /** w20's cleanup: give the credential back through the container the fresh instance was seeded with. */
    fun kotlin_seed_clear(): Long {
        tmpClearGeneric(pack)
        return pack.size.toLong()
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName hits=$hits calls=$calls label=$label count=$count ratio=$ratio " +
            "armed=$armed target=" + kotlin_target_id() + " anchor=" + kotlin_anchor_id() +
            " style=" + kotlin_style_id() + " refs=" + kotlin_style_refs() +
            " queue=" + kotlin_queue_size() + ":" + kotlin_queue_sum() +
            " rates=" + kotlin_rates_size() + ":" + kotlin_rates_sum() +
            " allies=" + kotlin_allies_text() + " pack=" + kotlin_pack_text() +
            " buddies=" + kotlin_buddies_text() + " styles=" + kotlin_styles_text()
    }
    fun kotlin_bulk_throwing_filter(one: RefCounted, two: RefCounted, retain: Boolean, reentrant: Boolean = false): String {
        packAlias = mutableListOf(one, two, one)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        var checks = 0
        val filter = object : AbstractCollection<RefCounted>() {
            override val size: Int get() = 2
            override fun iterator(): Iterator<RefCounted> = object : Iterator<RefCounted> {
                override fun hasNext(): Boolean = false
                override fun next(): RefCounted = throw NoSuchElementException()
            }
            override fun contains(element: RefCounted): Boolean {
                checks++
                if (reentrant) {
                    packAlias.removeAt(0)
                    throw IllegalStateException("filter-failed")
                }
                if (checks == 3) throw IllegalStateException("filter-failed")
                return if (checks == 1) !retain else retain
            }
        }
        var caught = false
        try {
            if (retain) packAlias.retainAll(filter) else packAlias.removeAll(filter)
        } catch (failure: IllegalStateException) {
            caught = failure.message == "filter-failed"
        }
        val unchanged = packAlias.size == 3 && packAlias[0].instanceId == one.instanceId &&
            packAlias[1].instanceId == two.instanceId && packAlias[2].instanceId == one.instanceId
        val balanced = one.referenceCount == initialOne - 2 + packAlias.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo - 1 + packAlias.count { it.instanceId == two.instanceId }
        packAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "caught=$caught balanced=$balanced released=$released checks=$checks unchanged=$unchanged"
    }

    fun kotlin_bulk_alias_filter(one: RefCounted, two: RefCounted, retain: Boolean, self: Boolean): String {
        packAlias = mutableListOf(one, two, one)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val filter = if (self) packAlias else packAlias.subList(0, 1)
        if (retain) packAlias.retainAll(filter) else packAlias.removeAll(filter)
        val balanced = one.referenceCount == initialOne - 2 + packAlias.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo - 1 + packAlias.count { it.instanceId == two.instanceId }
        val count = packAlias.size
        packAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "balanced=$balanced released=$released count=$count"
    }

    fun kotlin_bulk_replacing_filter(one: RefCounted, two: RefCounted, retain: Boolean): String {
        packAlias = mutableListOf(one, one)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val member = if (retain) two else one
        var checks = 0
        val filter = object : AbstractCollection<RefCounted>() {
            override val size: Int get() = 1
            override fun iterator(): Iterator<RefCounted> = object : Iterator<RefCounted> {
                var pending = true
                override fun hasNext(): Boolean = pending
                override fun next(): RefCounted {
                    if (!pending) throw NoSuchElementException()
                    pending = false
                    return member
                }
            }
            override fun contains(element: RefCounted): Boolean {
                checks++
                if (checks == 1) packAlias[0] = two
                return element.instanceId == member.instanceId
            }
        }
        if (retain) packAlias.retainAll(filter) else packAlias.removeAll(filter)
        val balanced = one.referenceCount == initialOne - 2 + packAlias.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo + packAlias.count { it.instanceId == two.instanceId }
        val empty = packAlias.isEmpty()
        packAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo
        return "balanced=$balanced released=$released empty=$empty checks=$checks"
    }
    fun kotlin_iterator_current_slot(one: RefCounted, two: RefCounted, mode: Long): String {
        packAlias = mutableListOf(one, one)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val backwards = mode == 1L || mode == 3L
        val cursor = if (backwards) packAlias.listIterator(packAlias.size) else packAlias.listIterator()
        if (backwards) cursor.previous() else cursor.next()
        var failures = 0
        if (mode == 5L) {
            packAlias.add(two)
            try { cursor.remove() } catch (failure: ConcurrentModificationException) { failures++ }
            try { cursor.set(one) } catch (failure: ConcurrentModificationException) { failures++ }
        } else if (mode == 4L) {
            cursor.set(two)
            cursor.set(one)
            cursor.remove()
        } else {
            packAlias[if (backwards) packAlias.size - 1 else 0] = two
            if (mode == 2L || mode == 3L) cursor.set(one) else cursor.remove()
        }
        val balanced = one.referenceCount == initialOne - 2 + packAlias.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo + packAlias.count { it.instanceId == two.instanceId }
        packAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo
        val failFast = mode != 5L || failures == 2
        return "balanced=$balanced released=$released fail_fast=$failFast mode=$mode"
    }

    fun kotlin_map_view_current_value(one: RefCounted, two: RefCounted, mode: Long): String {
        stylesAlias = mutableMapOf("a" to one, "b" to one)
        styles = stylesAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        var failedFast = false
        when (mode) {
            0L, 3L, 6L, 8L, 10L -> {
                val cursor = stylesAlias.keys.iterator()
                if (mode != 8L) {
                    val key = cursor.next()
                    if (mode == 3L) stylesAlias["extra"] = two
                    else if (mode == 6L) stylesAlias.entries.first { it.key == key }.setValue(two)
                    else if (mode != 10L) stylesAlias[key] = two
                    if (mode == 10L) cursor.remove()
                }
                try { cursor.remove() }
                catch (failure: ConcurrentModificationException) { failedFast = mode == 3L }
                catch (failure: IllegalStateException) { failedFast = mode == 8L || mode == 10L }
            }
            1L, 4L, 7L, 9L, 11L -> {
                val cursor = stylesAlias.values.iterator()
                if (mode != 9L) {
                    cursor.next()
                    if (mode == 4L) stylesAlias["extra"] = two
                    else if (mode == 7L) stylesAlias.entries.first { it.key == "a" }.setValue(two)
                    else if (mode != 11L) stylesAlias["a"] = two
                    if (mode == 11L) cursor.remove()
                }
                try { cursor.remove() }
                catch (failure: ConcurrentModificationException) { failedFast = mode == 4L }
                catch (failure: IllegalStateException) { failedFast = mode == 9L || mode == 11L }
            }
            else -> {
                val cursor = stylesAlias.entries.iterator()
                val entry = cursor.next()
                if (mode == 5L) stylesAlias["extra"] = two else stylesAlias[entry.key] = two
                try { cursor.remove() }
                catch (failure: ConcurrentModificationException) { failedFast = mode == 5L }
            }
        }
        val balanced = one.referenceCount == initialOne - 2 + stylesAlias.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo + stylesAlias.values.count { it.instanceId == two.instanceId }
        val refused = mode !in listOf(3L, 4L, 5L, 8L, 9L, 10L, 11L) || failedFast
        stylesAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo
        return "balanced=$balanced released=$released refused=$refused mode=$mode"
    }
    fun kotlin_map_bulk_views(one: RefCounted, two: RefCounted, view: Long, retain: Boolean, scenario: Long): String {
        stylesAlias = mutableMapOf("a" to one, "b" to one, "c" to two)
        styles = stylesAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val mutate: (Boolean) -> Unit = { replace ->
            if (replace) stylesAlias["a"] = two else stylesAlias.remove("a")
        }
        val result = when (view) {
            0L -> tmpMapBulkViews(stylesAlias.keys, stylesAlias.keys, retain, scenario, { it == "a" }, mutate)
            1L -> tmpMapBulkViews(stylesAlias.values, stylesAlias.values, retain, scenario,
                { it.instanceId == one.instanceId }, mutate)
            else -> tmpMapBulkViews(stylesAlias.entries, stylesAlias.entries, retain, scenario, { it.key == "a" }, mutate)
        }
        val expected = when (scenario) {
            1L, 2L -> if (retain) "abc" else ""
            3L, 4L, 6L -> "bc"
            7L -> if (retain) "" else "abc"
            5L -> if (view == 1L) "c" else "bc"
            else -> if (view == 1L) { if (retain) "ab" else "c" } else { if (retain) "a" else "bc" }
        }
        val keys = stylesAlias.keys.joinToString("")
        val contents = keys == expected
        val balanced = one.referenceCount == initialOne - 2 + stylesAlias.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo - 1 + stylesAlias.values.count { it.instanceId == two.instanceId }
        stylesAlias.clear()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "$result contents=$contents balanced=$balanced released=$released keys=$keys"
    }
    fun kotlin_entry_single_remove(one: RefCounted, two: RefCounted, mode: Long): String {
        stylesAlias = mutableMapOf("a" to one, "b" to one, "c" to two)
        styles = stylesAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        entryReplacementAlias = mutableMapOf("a" to one)
        val entries = stylesAlias.entries
        val saved = entries.first { it.key == "a" }
        val snapshot = tmpDetachedMapEntry("a", one)
        if (mode == 4L || mode == 5L) stylesAlias["a"] = two
        if (mode == 6L) stylesAlias["d"] = two
        if (mode == 7L) stylesAlias.remove("b")
        if (mode == 9L) saved.setValue(two)
        if (mode == 10L) stylesAlias.remove("a")
        if (mode == 25L) stylesAlias.clear()
        var keyReads = 0
        var valueReads = 0
        val custom = object : MutableMap.MutableEntry<String, RefCounted> {
            override val key: String get() {
                keyReads++
                when (mode) {
                    22L -> return if (keyReads == 1) "b" else "c"
                    23L -> return "c"
                    24L -> return if (keyReads == 1) "missing" else "b"
                    25L -> return "a"
                    26L -> {
                        stylesAlias["d"] = two
                        return "b"
                    }
                    27L -> {
                        stylesAlias.remove("a")
                        return "b"
                    }
                    28L -> {
                        styles = entryReplacementAlias
                        return "b"
                    }
                }
                if (mode == 12L) throw IllegalStateException("entry-failed")
                if (mode == 16L) stylesAlias["a"] = two
                return if (mode == 20L) "missing" else "a"
            }
            override val value: RefCounted get() {
                valueReads++
                if (mode == 24L || mode == 25L || mode == 11L || mode == 20L) throw IllegalStateException("entry-failed")
                if (mode == 13L) stylesAlias["a"] = two
                if (mode == 14L) stylesAlias["d"] = two
                if (mode == 15L) stylesAlias.remove("b")
                if (mode == 21L) styles = entryReplacementAlias
                return if (mode == 16L || mode == 23L) two else one
            }
            override fun setValue(newValue: RefCounted): RefCounted = throw UnsupportedOperationException()
        }
        var removed = false
        var failure = "none"
        try {
            removed = when (mode) {
                1L, 5L -> entries.remove(snapshot)
                2L -> entries.remove(tmpDetachedMapEntry("a", two))
                3L -> entries.remove(tmpDetachedMapEntry("missing", one))
                8L -> stylesAlias.entries.remove(saved)
                11L, 12L, 13L, 14L, 15L, 16L, 20L, 21L, 22L, 23L, 24L, 25L, 26L, 27L, 28L -> entries.remove(custom)
                17L -> stylesAlias.keys.remove("a")
                18L -> stylesAlias.values.remove(one)
                19L -> stylesAlias.remove("a") != null
                else -> entries.remove(saved)
            }
        } catch (problem: ConcurrentModificationException) {
            failure = "structural"
        } catch (problem: IllegalStateException) {
            if (problem.message != "entry-failed") throw problem
            failure = "getter"
        }
        val expectedFailure = when (mode) {
            6L, 7L, 10L, 14L, 15L -> "structural"
            11L, 12L -> "getter"
            else -> "none"
        }
        val expectedRemoved = mode in listOf(0L, 1L, 4L, 8L, 9L, 13L, 16L, 17L, 18L, 19L, 21L, 22L, 23L, 26L, 27L, 28L)
        val reads = mode < 22L || keyReads == 1 && valueReads == if (mode == 24L || mode == 25L) 0 else 1
        val protocol = failure == expectedFailure && (failure != "none" || removed == expectedRemoved) && reads
        val expectedKeys = when {
            mode == 18L || mode == 22L || mode == 28L -> "ac"
            mode == 23L -> "ab"
            mode == 25L -> ""
            mode == 26L -> "acd"
            mode == 27L -> "c"
            expectedRemoved || mode == 10L -> "bc"
            mode == 6L || mode == 14L -> "abcd"
            mode == 7L || mode == 15L -> "ac"
            else -> "abc"
        }
        val expectedA = if (mode == 5L || mode == 13L) two.instanceId else one.instanceId
        val keys = stylesAlias.keys.joinToString("")
        val contents = keys == expectedKeys &&
            (!stylesAlias.containsKey("a") || stylesAlias.getValue("a").instanceId == expectedA) &&
            (mode !in listOf(21L, 28L) || styles.keys.joinToString("") == "a" && styles.getValue("a").instanceId == one.instanceId)
        val balanced = one.referenceCount == initialOne - 2 + styles.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo - 1 + styles.values.count { it.instanceId == two.instanceId }
        stylesAlias.clear()
        val safe = one.referenceCount == initialOne - 2 + styles.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo - 1 + styles.values.count { it.instanceId == two.instanceId }
        styles = mapOf()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released removed=$removed failure=$failure mode=$mode keys=$keys key_reads=$keyReads value_reads=$valueReads"
    }


    fun kotlin_list_owning_bulk(one: RefCounted, two: RefCounted, mode: Long): String {
        val retain = mode >= 5L
        val scenario = mode % 5L
        var comparisons = 0
        class BulkRef(id: Long, private val group: Int, private val checking: Boolean) : RefCounted() {
            init { instanceId = id }
            override fun equals(other: Any?): Boolean {
                if (checking) {
                    comparisons++
                    if (scenario == 1L && comparisons == 3 || scenario == 4L && comparisons == 1)
                        throw IllegalStateException("membership-failed")
                    if (scenario == 2L && comparisons == 1) pack = listOf()
                    if (scenario == 3L && comparisons == 1) packAlias[0] = two
                }
                return other is BulkRef && group == other.group
            }
            override fun hashCode(): Int = group
        }
        val a: RefCounted = BulkRef(one.instanceId, 0, false)
        val b: RefCounted = BulkRef(two.instanceId, 1, false)
        val member: RefCounted = BulkRef(two.instanceId, if (retain) 1 else 0, true)
        val members: MutableList<RefCounted> = mutableListOf(member)
        packAlias = mutableListOf(a, b, a)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        var changed = false
        var failure = "none"
        try { changed = if (retain) packAlias.retainAll(members) else packAlias.removeAll(members) }
        catch (problem: IllegalStateException) {
            if (problem.message != "membership-failed") throw problem
            failure = "membership"
        }
        val failed = scenario == 1L || scenario == 4L
        val protocol = changed == !failed && failure == (if (failed) "membership" else "none") &&
            comparisons == (if (scenario == 4L) 1 else 3)
        val shape = packAlias.joinToString("") { if (it.instanceId == one.instanceId) "a" else "b" }
        val contents = shape == when (scenario) {
            1L -> "ba"
            4L -> "aba"
            else -> "b"
        }
        val active = scenario != 2L
        val balanced = one.referenceCount == initialOne - 2 + (if (active) packAlias.count { it.instanceId == one.instanceId } else 0) &&
            two.referenceCount == initialTwo - 1 + (if (active) packAlias.count { it.instanceId == two.instanceId } else 0)
        packAlias.clear()
        val safe = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        pack = listOf()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released comparisons=$comparisons mode=$mode shape=$shape failure=$failure"
    }

    fun kotlin_list_alias_comparing_bulk(one: RefCounted, two: RefCounted, mode: Long): String {
        val retain = mode >= 4L
        val scenario = mode % 4L
        var comparisons = 0
        class AliasRef(id: Long, private val group: Int) : RefCounted() {
            init { instanceId = id }
            override fun equals(other: Any?): Boolean {
                comparisons++
                if (scenario == 1L && comparisons == 3 || scenario == 3L && comparisons == 1)
                    throw IllegalStateException("alias-membership-failed")
                if (scenario == 2L && comparisons == 1) pack = listOf()
                return other is AliasRef && group == other.group
            }
            override fun hashCode(): Int = group
        }
        val a: RefCounted = AliasRef(one.instanceId, 0)
        val b: RefCounted = AliasRef(two.instanceId, 1)
        packAlias = mutableListOf(a, b, a)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val position = if (retain) 1 else 0
        val subset = packAlias.subList(position, position + 1)
        val members = if (scenario == 3L) packAlias else subset
        var changed = false
        var failure = "none"
        try {
            changed = if (retain) packAlias.retainAll(members) else packAlias.removeAll(members)
        } catch (problem: IllegalStateException) {
            if (problem.message != "alias-membership-failed") throw problem
            failure = "membership"
        }
        val failed = scenario == 1L || scenario == 3L
        val protocol = changed == !failed && failure == (if (failed) "membership" else "none") &&
            comparisons == (if (scenario == 3L) 1 else 3)
        val shape = packAlias.joinToString("") { if (it.instanceId == one.instanceId) "a" else "b" }
        val contents = shape == when (scenario) {
            1L -> "ba"
            3L -> "aba"
            else -> "b"
        }
        val active = scenario != 2L
        val balanced = one.referenceCount == initialOne - 2 + (if (active) packAlias.count { it.instanceId == one.instanceId } else 0) &&
            two.referenceCount == initialTwo - 1 + (if (active) packAlias.count { it.instanceId == two.instanceId } else 0)
        packAlias.clear()
        val safe = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        pack = listOf()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released comparisons=$comparisons mode=$mode shape=$shape failure=$failure"
    }

    fun kotlin_values_remove_equality(one: RefCounted, two: RefCounted, mode: Long): String {
        var comparisons = 0
        class EqualRef(id: Long) : RefCounted() {
            init { instanceId = id }
            override fun equals(other: Any?): Boolean {
                comparisons++
                if (mode == 2L || mode == 8L) stylesAlias["b"] = two
                if (mode == 3L) styles = mapOf()
                if (mode == 4L) throw IllegalStateException("equality-failed")
                if (mode == 7L) stylesAlias["extra"] = two
                return mode != 8L && other is EqualRef
            }
            override fun hashCode(): Int = 31
        }
        val stored: RefCounted = EqualRef(one.instanceId)
        stylesAlias = mutableMapOf("a" to one, "b" to stored, "c" to two)
        if (mode == 1L) stylesAlias["d"] = stored
        styles = stylesAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val originalOne = if (mode == 1L) 3 else 2
        val query: RefCounted = when (mode) {
            5L -> RefCounted()
            6L -> two
            else -> EqualRef(two.instanceId)
        }
        var removed = false
        var failure = "none"
        try { removed = stylesAlias.values.remove(query) }
        catch (problem: IllegalStateException) {
            if (problem.message != "equality-failed") throw problem
            failure = "equality"
        }
        val protocol = removed == (mode !in listOf(4L, 5L, 8L)) &&
            comparisons == (if (mode == 6L) 0 else 1) &&
            failure == (if (mode == 4L) "equality" else "none")
        val shape = stylesAlias.keys.joinToString("")
        val contents = shape == when (mode) {
            1L, 4L, 5L, 8L -> "abc"
            6L -> "ab"
            7L -> "acextra"
            else -> "ac"
        } && (mode != 8L || stylesAlias.getValue("b").instanceId == two.instanceId)
        val active = mode != 3L
        val balanced = one.referenceCount == initialOne - originalOne + (if (active) stylesAlias.values.count { it.instanceId == one.instanceId } else 0) &&
            two.referenceCount == initialTwo - 1 + (if (active) stylesAlias.values.count { it.instanceId == two.instanceId } else 0)
        stylesAlias.clear()
        val safe = one.referenceCount == initialOne - originalOne && two.referenceCount == initialTwo - 1
        styles = mapOf()
        val released = one.referenceCount == initialOne - originalOne && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released comparisons=$comparisons mode=$mode keys=$shape failure=$failure"
    }

    fun kotlin_list_remove_equality(one: RefCounted, two: RefCounted, mode: Long): String {
        var comparisons = 0
        class EqualRef(id: Long) : RefCounted() {
            init { instanceId = id }
            override fun equals(other: Any?): Boolean {
                comparisons++
                if (mode == 2L) packAlias[0] = two
                if (mode == 3L) pack = listOf()
                if (mode == 4L) throw IllegalStateException("equality-failed")
                if (mode == 7L) packAlias.add(two)
                if (mode == 8L) packAlias.add(0, two)
                if (mode == 9L) {
                    packAlias.removeAt(0)
                    packAlias.add(two)
                }
                if (mode == 10L) packAlias.subList(0, 1).clear()
                return mode != 6L && other is EqualRef
            }
            override fun hashCode(): Int = 31
        }
        val stored: RefCounted = EqualRef(one.instanceId)
        packAlias = mutableListOf(stored, if (mode == 1L) stored else one, two)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        val query: RefCounted = when (mode) {
            5L -> RefCounted()
            6L -> two
            else -> EqualRef(two.instanceId)
        }
        var removed = false
        var failure = "none"
        try { removed = packAlias.remove(query) }
        catch (_: ConcurrentModificationException) {
            failure = "shifted"
        } catch (problem: IllegalStateException) {
            if (problem.message != "equality-failed") throw problem
            failure = "equality"
        }
        val protocol = removed == (mode !in listOf(4L, 5L, 8L, 9L, 10L)) && comparisons == 1 &&
            failure == when (mode) {
                4L -> "equality"
                8L, 9L, 10L -> "shifted"
                else -> "none"
            }
        val shape = packAlias.joinToString("") { if (it.instanceId == one.instanceId) "a" else "b" }
        val contents = shape == when (mode) {
            4L, 5L -> "aab"
            6L -> "aa"
            7L, 9L -> "abb"
            8L -> "baab"
            else -> "ab"
        }
        val active = mode != 3L
        val balanced = one.referenceCount == initialOne - 2 + (if (active) packAlias.count { it.instanceId == one.instanceId } else 0) &&
            two.referenceCount == initialTwo - 1 + (if (active) packAlias.count { it.instanceId == two.instanceId } else 0)
        packAlias.clear()
        val safe = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        pack = listOf()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released comparisons=$comparisons mode=$mode shape=$shape failure=$failure"
    }

    fun kotlin_list_addall_snapshot(one: RefCounted, two: RefCounted, mode: Long): String {
        packAlias = mutableListOf(one, two)
        pack = packAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        var passes = 0
        val producer = object : AbstractCollection<RefCounted>() {
            override val size: Int get() = 2
            override fun iterator(): Iterator<RefCounted> {
                passes++
                val pass = passes
                var index = 0
                return object : Iterator<RefCounted> {
                    override fun hasNext(): Boolean = index < 2
                    override fun next(): RefCounted {
                        if (!hasNext()) throw NoSuchElementException()
                        if (mode == 6L && index == 1) throw IllegalStateException("source-failed")
                        if (mode == 7L && index == 0) pack = listOf()
                        index++
                        return if (pass == 1) one else two
                    }
                }
            }
        }
        val incoming: Collection<RefCounted> = when (mode) {
            0L -> packAlias
            1L, 2L -> packAlias.subList(0, 2)
            3L -> listOf(two, one)
            8L, 9L, 10L -> listOf()
            11L -> packAlias.subList(1, 2)
            else -> producer
        }
        var changed = false
        var failure = "none"
        try {
            changed = when (mode) {
                0L, 1L, 3L -> packAlias.addAll(1, incoming)
                5L, 9L -> packAlias.addAll(-1, incoming)
                10L -> packAlias.addAll(2, incoming)
                11L -> packAlias.addAll(0, incoming)
                else -> packAlias.addAll(incoming)
            }
        } catch (problem: IllegalStateException) {
            if (problem.message != "source-failed") throw problem
            failure = "source"
        } catch (problem: IndexOutOfBoundsException) { failure = "index" }
        val protocol = failure == (if (mode == 5L || mode == 9L) "index" else if (mode == 6L) "source" else "none") &&
            changed == (mode !in listOf(5L, 6L, 8L, 9L, 10L)) && (mode !in 4L..7L || passes == 1)
        val shape = packAlias.joinToString("") { if (it.instanceId == one.instanceId) "a" else "b" }
        val expected = when (mode) {
            0L, 1L -> "aabb"
            2L -> "abab"
            3L -> "abab"
            5L, 6L, 8L, 9L, 10L -> "ab"
            11L -> "bab"
            else -> "abaa"
        }
        val contents = shape == expected
        val active = mode != 7L
        val balanced = one.referenceCount == initialOne - 1 + (if (active) packAlias.count { it.instanceId == one.instanceId } else 0) &&
            two.referenceCount == initialTwo - 1 + (if (active) packAlias.count { it.instanceId == two.instanceId } else 0)
        packAlias.clear()
        val safe = one.referenceCount == initialOne - 1 && two.referenceCount == initialTwo - 1
        pack = listOf()
        val released = one.referenceCount == initialOne - 1 && two.referenceCount == initialTwo - 1
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released passes=$passes mode=$mode shape=$shape failure=$failure"
    }

    fun kotlin_map_putall_producer(one: RefCounted, two: RefCounted, mode: Long): String {
        stylesAlias = mutableMapOf("a" to one, "b" to one)
        styles = stylesAlias
        val initialOne = one.referenceCount
        val initialTwo = two.referenceCount
        putAllIncomingAlias = mutableMapOf("a" to two, "b" to two)
        entryReplacementAlias = mutableMapOf("kept" to one)
        var traversals = 0
        var reads = 0
        var first = two
        var second = two
        var switched = false
        val producer = object : AbstractMap<String, RefCounted>() {
            override val entries: Set<Map.Entry<String, RefCounted>> =
                object : AbstractSet<Map.Entry<String, RefCounted>>() {
                    override val size: Int get() = 2
                    override fun iterator(): Iterator<Map.Entry<String, RefCounted>> {
                        traversals++
                        val pass = traversals
                        var index = 0
                        return object : Iterator<Map.Entry<String, RefCounted>> {
                            override fun hasNext(): Boolean {
                                if (mode == 12L && index == 1 && !switched) {
                                    switched = true
                                    styles = entryReplacementAlias
                                }
                                return index < 2
                            }
                            override fun next(): Map.Entry<String, RefCounted> {
                                if (!hasNext()) throw NoSuchElementException()
                                if (index == 1 && (mode == 1L && pass == 2 || mode == 2L))
                                    throw IllegalStateException("source-failed")
                                val position = index++
                                return object : MutableMap.MutableEntry<String, RefCounted> {
                                    override val key: String get() {
                                        if (mode == 11L && position == 0) styles = entryReplacementAlias
                                        return if (position == 0) "a" else "b"
                                    }
                                    override val value: RefCounted get() {
                                        reads++
                                        if (mode == 3L && position == 1) throw IllegalStateException("source-failed")
                                        if (position == 0 && (mode == 5L || mode == 6L)) styles = entryReplacementAlias
                                        if (mode == 6L) throw IllegalStateException("source-failed")
                                        if (mode == 7L && position == 0) stylesAlias["a"] = one
                                        if (mode == 9L && position == 0) {
                                            styles = entryReplacementAlias
                                            setValue(one)
                                        }
                                        if (mode == 10L && position == 0 && reads > 2) setValue(one)
                                        return if (position == 0) first else second
                                    }
                                    override fun setValue(newValue: RefCounted): RefCounted {
                                        val previous = if (position == 0) first else second
                                        if (position == 0) first = newValue else second = newValue
                                        putAllIncomingAlias[if (position == 0) "a" else "b"] = newValue
                                        return previous
                                    }
                                }
                            }
                        }
                    }
                }
        }
        if (mode == 8L) putAllIncomingAlias.clear()
        val incoming: Map<String, RefCounted> = when (mode) {
            0L, 8L -> putAllIncomingAlias
            4L -> stylesAlias
            else -> producer
        }
        var failure = "none"
        try { stylesAlias.putAll(incoming) }
        catch (problem: IllegalStateException) {
            if (problem.message != "source-failed") throw problem
            failure = "source"
        }
        val sourceUsed = mode !in listOf(0L, 4L, 8L)
        val expectedFailure = if (mode == 2L || mode == 3L || mode == 6L) "source" else "none"
        val protocol = failure == expectedFailure && (!sourceUsed || traversals == 1)
        val expectedFirst = if (mode == 4L || mode == 6L || mode == 8L || mode == 9L) one.instanceId else two.instanceId
        val expectedSecond = if (mode in listOf(2L, 3L, 4L, 6L, 8L)) one.instanceId else two.instanceId
        val contents = stylesAlias.size == 2 && stylesAlias.getValue("a").instanceId == expectedFirst &&
            stylesAlias.getValue("b").instanceId == expectedSecond
        val active = if (mode in listOf(5L, 6L, 9L, 11L, 12L)) entryReplacementAlias else stylesAlias
        val balanced = one.referenceCount == initialOne - 2 + active.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo + active.values.count { it.instanceId == two.instanceId }
        stylesAlias.clear()
        val safe = one.referenceCount == initialOne - 2 + active.values.count { it.instanceId == one.instanceId } &&
            two.referenceCount == initialTwo + active.values.count { it.instanceId == two.instanceId }
        styles = mapOf()
        val released = one.referenceCount == initialOne - 2 && two.referenceCount == initialTwo
        return "protocol=$protocol contents=$contents balanced=$balanced safe=$safe released=$released passes=$traversals reads=$reads failure=$failure mode=$mode"
    }
}

/**
 * The generic helpers `kotlin_generic_alias_add` (w18) mutates through.
 *
 * Their element type is `T`, so the ownership pass can neither rewrite them nor refuse them, and it does neither: a
 * generic helper is ordinary Kotlin and stays legal. What makes them safe anyway is that the container handed to them
 * is an `OwnedList`/`OwnedMap`, which *is* a `MutableList`/`MutableMap` — so `as MutableList<T>` reaches the hooks that
 * take and give back the element's reference rather than escaping them.
 */
private fun <T> tmpAppendGeneric(xs: List<T>, value: T) {
    (xs as MutableList<T>).add(value)
}

private fun <K, V> tmpPutGeneric(xs: Map<K, V>, key: K, value: V) {
    (xs as MutableMap<K, V>)[key] = value
}

private fun <T> tmpClearGeneric(xs: List<T>) {
    (xs as MutableList<T>).clear()

}

private fun <E> tmpMapBulkViews(view: MutableCollection<E>, alias: Collection<E>, retain: Boolean,
    scenario: Long, matches: (E) -> Boolean, mutate: (Boolean) -> Unit): String {
    var checks = 0
    val members = view.filter { if (scenario in 3L..6L) matches(it) != retain else matches(it) }
    val filter = object : AbstractCollection<E>() {
        override val size: Int get() = members.size
        override fun iterator(): Iterator<E> = members.iterator()
        override fun contains(element: E): Boolean {
            checks++
            if (scenario == 3L && checks == 2) throw IllegalStateException("membership-failed")
            if (checks == 1) {
                if (scenario == 4L || scenario == 6L) mutate(false)
                if (scenario == 5L) mutate(true)
                if (scenario == 6L) throw IllegalStateException("membership-failed")
            }
            return if (scenario in 3L..6L) matches(element) != retain else matches(element)
        }
    }
    val input = when (scenario) { 1L -> view; 2L -> alias; 7L -> emptyList<E>(); else -> filter }
    var changed = false
    var failure = "none"
    try {
        changed = if (retain) view.retainAll(input) else view.removeAll(input)
    } catch (problem: ConcurrentModificationException) {
        failure = "structural"
    } catch (problem: IllegalStateException) {
        if (problem.message != "membership-failed") throw problem
        failure = "membership"
    }
    val expectedFailure = when (scenario) { 3L, 6L -> "membership"; 4L -> "structural"; else -> "none" }
    val expectedChanged = !(scenario == 7L && !retain || scenario in 1L..2L && retain)
    val protocol = failure == expectedFailure && (failure != "none" || changed == expectedChanged)
    return "protocol=$protocol checks=$checks failure=$failure"
}

private fun <K, V> tmpDetachedMapEntry(storedKey: K, initialValue: V): MutableMap.MutableEntry<K, V> =
    object : MutableMap.MutableEntry<K, V> {
        private var stored = initialValue
        override val key: K get() = storedKey
        override val value: V get() = stored
        override fun setValue(newValue: V): V {
            val old = stored
            stored = newValue
            return old
        }
    }
