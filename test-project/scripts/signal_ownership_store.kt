package test.project

import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Signal

class SignalOwnershipStore : GodotScript() {
    var hits = 0L

    // phase1l.gd:93 sweeps every res://scripts/*.kt and calls kotlin_state(); a store without it fails regression-1l.
    fun kotlin_state(): String = "script=SignalOwnershipStore"

    /** The emitter side: one INT argument, published under the same name in both languages. */
    @Signal fun kotlin_ping(amount: Long) {}

    /** The handler side: a plain script method, so Callable(host, "kotlin_on_ping") is a non-custom callable. */
    fun kotlin_on_ping(amount: Long) {
        hits = hits + 1
    }

    fun kotlin_hits(): Long = hits

    /** A pure method for the bind-identity cell, which connects and disconnects without ever emitting. */
    fun kotlin_plain(x: Long): Long = x * 2L

    fun kotlin_handler_callable(): Callable = Godot.methodCallable(this, SignalOwnershipStore::kotlin_on_ping)

    fun kotlin_click() { hits += 10L }

    fun kotlin_click_callable(): Callable = Godot.methodCallable(this, SignalOwnershipStore::kotlin_click)

    fun kotlin_fresh_callable(): Callable = Godot.makeCallable(this, "fresh") { _ -> hits += 1L }

    fun kotlin_callback_guards(): Boolean {
        val before = hits
        val one = kotlin_handler_callable()
        val zero = kotlin_click_callable()
        return !one.callWith() && !one.callWith("wrong") && !one.callWith(1L, 2L) &&
            !zero.call(1L) && !zero.callWith(1L) && hits == before
    }

    fun kotlin_release_handler(): Boolean = kotlin_handler_callable().release()
}
