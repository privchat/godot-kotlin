// Callable-boundary driver for scene/callable_probe.gd (#42 — A3's last missing boundary type, A5's lifetime rules).
//
// Two directions, and this file is written so a driver can measure each of them separately:
//  * **incoming** — GDScript hands a callable to a Kotlin method. `kotlin_fire` uses it inside the call that
//    received it, `kotlin_stash` keeps the *borrow* and `kotlin_stale` tries it after the call ended, and
//    `kotlin_retain`/`kotlin_fire_kept`/`kotlin_release_kept` are the same argument kept on purpose.
//  * **outgoing** — `kotlin_make`/`kotlin_reuse` answer a closure this script built, which GDScript can store in a
//    variable, connect to a signal of its own, and call frames later.
//
// `kept` and `made` are typed fields, not `@Export`s: a callable has no Inspector widget, and the point of holding
// them in fields is that they are owned by *this* script instance and have to die with it.
package test.project

import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.GodotSignal
import godot.scripting.Signal

class CallableStore : GodotScript() {
    @Export var label: String = "callablestore"

    // P5-92 (matrix 1.13) — a Callable and a Signal as exported properties: GDScript's `@export var x: Callable` /
    // `Signal`. The property owns a retained copy of the callable it was set to; `null` is the empty value.
    @Export var trigger: Callable? = null
    @Export var relay: GodotSignal? = null

    var fires = 0L
    var total = 0L
    var kept: Callable? = null
    var made: Callable? = null

    /** Fires a callable argument while it is still borrowed, and reports what the wrapper said about itself. */
    fun kotlin_fire(argument: Callable, value: Long): String {
        val called = argument.call(value)
        return "called=" + called + " valid=" + argument.isValid() + " borrowed=" + argument.isBorrowed
    }

    /**
     * Fires one borrow twice with a *nested* Kotlin dispatch between the two — the callable's own call runs a
     * GDScript lambda that reaches back into a script method, and that inner frame ends while this one is still
     * running. A borrow that expired with the inner call would answer false here, which is why the second fire and
     * the `valid` in the middle are the point of this method rather than the first fire.
     */
    fun kotlin_fire_nested(argument: Callable, value: Long): String {
        val first = argument.call(value)
        val stillValid = argument.isValid()
        val second = argument.call(value)
        return "first=" + first + " valid=" + stillValid + " second=" + second
    }

    /** Keeps the borrowed wrapper in a field without retaining it — the case that must expire, not dangle. */
    fun kotlin_stash(argument: Callable): String {
        kept = argument
        return "stashed borrowed=" + argument.isBorrowed + " retained=" + argument.isRetained
    }

    /** The same wrapper after the call that produced it ended: refused, and refused without touching freed memory. */
    fun kotlin_stale(): String {
        val item = kept
        if (item == null) return "none"
        return "valid=" + item.isValid() + " called=" + item.call(2L)
    }

    /** The borrowed wrapper, copied into storage this instance owns. */
    fun kotlin_retain(argument: Callable): String {
        val kept = argument.retainFor(this)
        this.kept = kept
        return "retained=" + kept.isRetained + " valid=" + kept.isValid()
    }

    /** Fires whatever the field holds — the only way to show a retained callable really crossed frames. */
    fun kotlin_fire_kept(value: Long): String {
        val item = kept
        if (item == null) return "none"
        return "called=" + item.call(value) + " valid=" + item.isValid() + " retained=" + item.isRetained
    }

    /** Gives the retained copy back and immediately tries the wrapper again, which must now be dead. */
    fun kotlin_release_kept(): String {
        val item = kept
        if (item == null) return "none"
        val gave = item.release()
        return "released=" + gave + " again=" + item.call(9L)
    }

    /** A one-argument method with no side effect, for a driver that needs a callable whose object can die. */
    fun kotlin_noop(value: Long): String {
        return "noop=" + value
    }

    /** A fresh closure each call, fired by whoever holds it. The capture is this instance's own fields. */
    fun kotlin_make(): Callable {
        return Godot.makeCallable(this, "made") { v -> fires = fires + 1 ; total = total + v }
    }

    /** The same closure on every call, so GDScript can compare two Variants that came from one handout. */
    fun kotlin_reuse(): Callable {
        val existing = made
        if (existing != null) return existing
        val fresh = Godot.makeCallable(this, "reused") { v -> fires = fires + 1 ; total = total + v }
        made = fresh
        return fresh
    }

    /** Giving a handout back early, while GDScript may or may not still hold it. */
    fun kotlin_release_made(): String {
        val item = made
        if (item == null) return "none"
        val gave = item.release()
        made = null
        return "released=" + gave + " valid=" + item.isValid()
    }

    /** P5-92 — fires the exported callable, i.e. the copy the property kept after the `set` that delivered it ended. */
    fun kotlin_fire_export(value: Long): String {
        val item = trigger ?: return "none"
        return "called=" + item.call(value) + " retained=" + item.isRetained + " valid=" + item.isValid()
    }

    /** P5-92 — emits the exported signal value. */
    fun kotlin_emit_relay(value: Long): String {
        val item = relay ?: return "none"
        item.emit(value)
        return "emitted " + item.name
    }

    // P5-95 (matrix 1.13) — Callable and GodotSignal as container elements of parameters and returns.
    var keptElement: Callable? = null
    var staleElement: Callable? = null

    /** Fires every element while borrowed, keeps the last with `retainFor` and the first without (it must expire). */
    fun kotlin_fire_all(items: List<Callable>, value: Long): String {
        var fired = 0
        for (item in items) if (item.call(value)) fired++
        keptElement = items.lastOrNull()?.retainFor(this)
        staleElement = items.firstOrNull()
        return "fired=" + fired + " borrowed=" + items.all { it.isBorrowed }
    }

    fun kotlin_fire_kept_element(value: Long): String =
        "kept=" + keptElement?.call(value) + " stale=" + staleElement?.isValid()

    fun kotlin_fire_map(items: Map<String, Callable>, value: Long): String =
        items.entries.sortedBy { it.key }.joinToString(",") { it.key + "=" + it.value.call(value) }

    /** A `List<Callable>` return: the retained element and a handout-free empty slot are not mixed — only live ones. */
    fun kotlin_callables(): List<Callable> = listOfNotNull(keptElement)

    fun kotlin_callable_map(): Map<String, Callable> = keptElement?.let { mapOf("kept" to it) } ?: mapOf()

    fun kotlin_signals(items: List<GodotSignal>): List<GodotSignal> = items.reversed()

    fun kotlin_signal_map(items: Map<String, GodotSignal>): Map<String, GodotSignal> =
        items.mapValues { (_, signal) -> GodotSignal(signal.objectId, signal.name + "_echo") }

    /** P5-95 — a `GodotSignal` as a `@Signal` parameter: published as SIGNAL, emitted as the Signal value. */
    @Signal fun kotlin_relayed(what: GodotSignal) {
        emitSignal(::kotlin_relayed, what)
    }

    fun kotlin_relay(what: GodotSignal): String {
        kotlin_relayed(what)
        return "relayed " + what.name
    }

    // P5-96 (matrix 1.13) — Callable and Signal containers as exports (`Array[Callable]`, `Dictionary[String, Signal]`…).
    @Export var hooks: List<Callable> = listOf()
    @Export var handlers: Map<String, Callable> = mapOf()
    @Export var beacons: List<GodotSignal> = listOf()
    @Export var cues: Map<String, GodotSignal> = mapOf()

    fun kotlin_fire_hooks(value: Long): String =
        "fired=" + hooks.count { it.call(value) } + " retained=" + hooks.all { it.isRetained }

    fun kotlin_fire_handler(key: String, value: Long): String = "called=" + handlers[key]?.call(value)

    fun kotlin_cue(key: String, value: Long): String {
        val item = cues[key] ?: return "none"
        item.emit(value)
        return "cued " + item.name + " beacons=" + beacons.joinToString("+") { it.name }
    }

    // P5-98 (matrix 2.6) — `vararg` of Callable, container, math, StringName and narrow numeric elements.
    fun kotlin_fire_each(value: Long, vararg hooks: Callable): String =
        "fired=" + hooks.count { it.call(value) } + " borrowed=" + hooks.all { it.isBorrowed }

    fun kotlin_list_sums(vararg lists: List<Long>): String = lists.joinToString(",") { it.sum().toString() }

    fun kotlin_points(vararg points: godot.scripting.Vector2): String = points.joinToString("+") { "${it.x},${it.y}" }

    fun kotlin_names_of(vararg names: godot.scripting.StringName): String = names.joinToString(",") { it.text }

    fun kotlin_ints(vararg xs: Int): Int = xs.sum()

    fun kotlin_export_state(): String = "trigger=" + (trigger != null) + " relay=" + (relay?.name ?: "null")

    fun kotlin_counts(): String {
        return "fires=" + fires + " total=" + total
    }

    fun kotlin_reset(): String {
        fires = 0
        total = 0
        return "reset"
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label fires=$fires total=$total kept=${kept != null} made=${made != null}"
    }
}
