// P5-316 — matrix 1.13 (StringName / Callable / Signal) + 6.3 (closure / Callable / signal ownership) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/SignalMetaStore.cs) declares the same three signals with genuine
// C# `[Signal]` delegates. The shared driver signal_meta_probe.gd reads the engine's real signal-metadata path
// (Object.get_signal_list), connects a GDScript handler, emits through Object.emit_signal and disconnects, and probes
// Callable validity before and after the host is freed — in BOTH the Kotlin project and the official .NET reference
// project. Nothing here reads a language-private ledger.
//
// What is shared with C# (asserted in the driver): the three signal names published with their argument counts and
// Variant types (Long/long -> INT, String/string -> STRING); a connect/emit/disconnect round trip counted by a GDScript
// handler; a Callable built from a script method answering is_valid()==true and calling through; and the engine
// refusing a Callable whose host was freed (is_valid()==false). What may differ (printed as data, never asserted as a
// shared pass): the published argument names, the signal flags and the per-argument usage. C# names a signal by
// stripping the required "EventHandler" suffix from the delegate (ScriptSignalsGenerator.cs:138-139), takes argument
// names from the delegate parameters (:465), and publishes MethodFlags.Default (:473) with PropertyUsageFlags.Default
// per argument (:481); the Kotlin table publishes its own spelling, recorded cell by cell.
package test.project

import godot.scripting.Node2D
import godot.scripting.Signal

class SignalMetaStore : Node2D() {
    fun kotlin_state(): String = "script=SignalMetaStore"

    /** 1.13 — one INT argument; the driver emits it through the engine, not by calling a Kotlin-only method. */
    @Signal fun kotlin_ping(amount: Long) {}

    /** 1.13 — two arguments of different Variant types (INT then STRING), in declaration order. */
    @Signal fun kotlin_pair(amount: Long, tag: String) {}

    /** 1.13 — the zero-argument shape: published with an empty argument list. */
    @Signal fun kotlin_bare() {}

    /** 6.3 — a plain script method to build a Callable from for the validity / freed-host ownership cells. */
    fun kotlin_plain(x: Long): Long = x * 2L
}