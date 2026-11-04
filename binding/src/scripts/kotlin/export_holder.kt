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

    // The Kotlin-side assignment path, deliberately: a field write never reaches `set()`, so no property lease is
    // taken and the only reference left is the one the local owned. `kotlin_keep_style_direct` is the same write
    // with the host-owned creation reference kept, which is what a script has to do to hold one on this side.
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

    // --- P0-2: the Kotlin-side write path, which reaches no `set()` callback ------------------------------------
    //
    // Every method below is an ordinary field write — the same statement a game would write — and none of them
    // announces itself to the engine. `PropertyRefs.reconcile` runs when the dispatch that contains them returns,
    // which is what makes the property's reference come back at the end of the call instead of at the death of the
    // host. `export_probe.gd` case group k measures that, and the *liveness* of the resource rather than its
    // reference count, because a count read from GDScript also carries the Variant that read it.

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
    // and the elements change underneath it. Nothing about the field is reassigned, so the only thing that can
    // notice is a read-back at the dispatch boundary.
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
     * The second entry point into user code: a signal handler is not a `siCall`, so if the reconcile only ran there
     * a closure's write would stay unowned until the next method call happened to arrive.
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
