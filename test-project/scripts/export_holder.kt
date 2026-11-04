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
    // field stops naming it and not when the dispatch unwinds; `PropertyRefs.reconcile` at the boundary is the
    // defence line behind that, and the only thing left for it is a mutable alias changed between two accesses.
    // `export_probe.gd` case group k measures it, and the *liveness* of the resource rather than its reference count
    // read from GDScript, because that count also carries the Variant which read it.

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
    // and the elements change underneath it, so no setter ever runs. The container's own getter settles the tickets
    // against what the value names now, which is why each method below reads the property back — that read is what
    // owns the change, and the dispatch-boundary pass is only the net behind it.
    private var packAlias: MutableList<RefCounted> = mutableListOf()
    private var stylesAlias: MutableMap<String, RefCounted> = mutableMapOf()

    fun kotlin_pack_begin(): Long {
        packAlias = mutableListOf()
        pack = packAlias
        return pack.size.toLong()
    }

    fun kotlin_pack_add(other: RefCounted): Long {
        packAlias.add(other)
        return pack.size.toLong()
    }

    fun kotlin_pack_remove_last(): Long {
        if (packAlias.isNotEmpty()) packAlias.removeAt(packAlias.size - 1)
        return pack.size.toLong()
    }

    fun kotlin_styles_begin(): Long {
        stylesAlias = mutableMapOf()
        styles = stylesAlias
        return styles.size.toLong()
    }

    fun kotlin_styles_put(key: String, other: RefCounted): Long {
        stylesAlias[key] = other
        return styles.size.toLong()
    }

    fun kotlin_styles_remove(key: String): Long {
        stylesAlias.remove(key)
        return styles.size.toLong()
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
     * w3 — the mutable-alias cycle end to end inside one call: add through the retained alias (no setter runs), read
     * the property so its getter settles, drop the creation credential, then remove through the alias and settle
     * again. The resource is born and dies between the two, without the method ever returning.
     */
    fun kotlin_write_pack_cycle(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        packAlias.add(fresh)
        val settled = pack.size
        val added = fresh.referenceCount
        val died = fresh.release()
        val heldAlive = fresh.isAlive
        val held = if (heldAlive) fresh.referenceCount else -1L
        packAlias.removeAt(packAlias.size - 1)
        val removed = pack.size
        return "id=$id settled=$settled added=$added died=$died heldAlive=$heldAlive held=$held " +
            "removed=$removed dead=" + !fresh.isAlive
    }

    /** w3's map twin: the keys are strings and owe nothing, the values are the whole question. */
    fun kotlin_write_styles_cycle(): String {
        val fresh = Godot.instantiateRef("Gradient", this)
        val id = fresh.instanceId
        stylesAlias["w"] = fresh
        val settled = styles.size
        val added = fresh.referenceCount
        val died = fresh.release()
        val heldAlive = fresh.isAlive
        val held = if (heldAlive) fresh.referenceCount else -1L
        stylesAlias.remove("w")
        val removed = styles.size
        return "id=$id settled=$settled added=$added died=$died heldAlive=$heldAlive held=$held " +
            "removed=$removed dead=" + !fresh.isAlive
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

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName hits=$hits calls=$calls label=$label count=$count ratio=$ratio " +
            "armed=$armed target=" + kotlin_target_id() + " anchor=" + kotlin_anchor_id() +
            " style=" + kotlin_style_id() + " refs=" + kotlin_style_refs() +
            " queue=" + kotlin_queue_size() + ":" + kotlin_queue_sum() +
            " rates=" + kotlin_rates_size() + ":" + kotlin_rates_sum() +
            " allies=" + kotlin_allies_text() + " pack=" + kotlin_pack_text() +
            " buddies=" + kotlin_buddies_text() + " styles=" + kotlin_styles_text()
    }
}
