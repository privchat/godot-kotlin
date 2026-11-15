// P5-327 — matrix 6.3 (closure / Callable / signal ownership), source.
//
// The C# reference (parity/csharp-reference/scripts/SignalOwnershipStore.cs) publishes the same signal and the same
// handler method. The shared driver signal_ownership_probe.gd measures connection IDENTITY and the two teardown
// orders through the engine's own Object.connect / disconnect / is_connected / get_signal_connection_list, in BOTH
// the Kotlin project and the official .NET reference project. Nothing here reads a language-private ledger.
//
// kotlin_handler_callable() is the one deliberately language-shaped cell: each side hands back "a callable for the
// same handler" in its own idiom. Kotlin builds a fresh closure handout, whose engine custom callable carries
// equal_func = null (CallableBridge.kt:782-784) and therefore compares by call_func + userdata pointer
// (gdextension_interface.cpp:65-73). C# hands back Callable.From<long>(kotlin_on_ping), whose ManagedCallable
// compares by delegate handle and then Delegate.Equals (managed_callable.cpp:42-56, DelegateUtils.cs:24). The driver
// prints what the engine does with two of them as data, never as a shared pass/fail.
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

    /** 6.3 — a fresh closure handout each call: the Kotlin spelling of "a callable for kotlin_on_ping". */
    fun kotlin_handler_callable(): Callable = Godot.makeCallable(this, "kotlin_on_ping") { _ -> hits = hits + 1 }
}