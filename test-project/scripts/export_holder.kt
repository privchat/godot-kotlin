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
