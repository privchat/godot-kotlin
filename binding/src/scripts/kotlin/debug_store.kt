// B7b acceptance script for scene/debugger_probe.gd: the Kotlin side of Godot's script-debugger protocol.
//
// Every method here exists to be *called by the engine* and to hand control back to the driver from inside that
// call, because a debug virtual is a question about the stack that is running when it is asked. The hook argument
// is the only way to be inside a Kotlin frame and in GDScript at the same time; the driver uses it to call
// `Engine.capture_script_backtraces(true)`, to re-enter this script for a second frame, to capture from a worker
// thread, and to `push_error` so the engine's own print path asks for the frames too.
//
// Signatures are deliberately one line each: the driver reads this file back and compares the reported
// `get_frame_line` against the line its own search finds, so a wrapped signature would make the two disagree
// about which line a declaration is on.
//
// `kotlin_state` is not part of the debugger protocol — it is the price of being deployed at all. `phase1l.gd`
// enumerates every `.kt` under `res://scripts/`, instantiates each on a Node2D and calls `kotlin_state` on it,
// so a script without one aborts that driver's `_ready` mid-loop; the abort leaves its Script reference held
// through static destruction, which is the SIGSEGV `phase1l.gd`'s own header documents.
package test.project

import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.GodotScript

/** Names every [CountedDelegate] read, in order, for `debug_delegate_reads`. */
private val delegateReads = mutableListOf<String>()

class DebugStore : GodotScript() {
    @Export var label: String = "debugstore"

    @Export var count: Long = 7

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label count=$count"
    }

    /** One engine→Kotlin call; [hook] runs, and captures, while this frame is the innermost one. */
    fun debug_capture(hook: Callable, note: String, times: Long): String {
        val fired = hook.callWith(note, times)
        return "fired=" + fired + " note=" + note + " times=" + times
    }

    /**
     * Throws after the hook has run, so the driver can read the stack *and* prove the frame is gone afterwards.
     * The `finally` in `siCall` is what makes "gone" true for an unwinding body rather than only for a returning
     * one, and without this method that branch would be untested.
     */
    fun debug_throw(hook: Callable, note: String): String {
        hook.callWith(note)
        error("debug-boom")
    }

    // P5-24 — nested members for the debugger (matrix 5.5). Declared after the methods so adding a field never moves
    // the two lines the IDE check stops on. The engine's debugger front end expands these from the Variants
    // `_debug_get_stack_level_members` reports, the same way it expands a GDScript member.
    @Export var trail: List<Long> = listOf()

    @Export var tags: Map<String, String> = mapOf()

    @Export var gear: godot.scripting.RefCounted? = null

    // Matrix 5.5 — plain fields, no `@Export`: scalars get a read-only debugger member row after the exports
    // (declared type or a lone literal's type) — a private one too (P5-66, through an accessor the rewrite inserts on
    // the class's closing line); since P5-114/P5-115 a non-literal initializer is read dynamically and a `by lazy`
    // through its delegate (shown as not initialized until something reads it — the debugger never does).
    var hits = 0L
    var ratio: Double = 0.25
    var mode = "idle"
    var armed: Boolean = true
    var small = 3
    var note: String? = null
    private var secret = 9L
    val lazyTotal by lazy { 11L }
    var derived = listOf(1L).size

    // P5-67 — fields of exportable non-scalar types: an object, a container and a math struct, read by the export
    // channel's own expressions.
    var buddy: godot.scripting.RefCounted? = null
    var path: List<Long> = listOf()
    var spot: godot.scripting.Vector2 = godot.scripting.Vector2(0.0, 0.0)

    // P5-338 — delegates that are not `lazy`. The debugger lists them and withholds the value: `getValue` here is
    // [CountedDelegate]'s own code, and a breakpoint reading a field must not run it. The class records every read in
    // [delegateReads], which `debug_delegate_reads` reports, so a row that reached through the delegate fails the probe.
    val counted: Long by CountedDelegate("counted", 3L)
    private val hidden: Long by CountedDelegate("hidden", 4L)

    /** Changes the plain fields, so the debugger has to read live state rather than the initializers. */
    fun debug_bump(): Long {
        hits += 5
        mode = "busy"
        note = "seen"
        small = secret.toInt() + derived
        path = listOf(2L, 4L)
        spot = godot.scripting.Vector2(1.5, -2.0)
        return hits
    }

    /** How many times a delegated field's `getValue` has run — the probe requires `0` after it listed the members. */
    fun debug_delegate_reads(): Long = delegateReads.size.toLong()

    private fun count_for_lookup_probe(): Long {
        return this.count
    }
}

/** A property delegate the debugger cannot look through: reading it *is* running the author's code. */
private class CountedDelegate(private val name: String, private val initial: Long) {
    operator fun getValue(owner: Any?, property: kotlin.reflect.KProperty<*>): Long {
        delegateReads.add(name)
        return initial
    }
}
