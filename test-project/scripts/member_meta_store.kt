// P5-317 — matrix 2.14 (`obj.method_name` property-form handle) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/MemberMetaStore.cs) declares the same methods, signal and exported
// property. The shared driver member_meta_probe.gd reads them back through the engine's real named-property path: in
// GDScript `holder.kotlin_hello` is one GET_NAMED opcode that asks the script instance, so a method name has to answer
// a real Callable, a signal name a real Signal, and a declared property its value — in BOTH the Kotlin project and the
// official .NET reference project. Nothing here reads a language-private ledger.
//
// What is shared with C# (asserted in the driver): a method name read as an attribute yields a CALLABLE that is_valid(),
// answers get_argument_count() from the published method list (0 and 2) and calls through; a signal name read as an
// attribute yields a SIGNAL whose get_name() is the signal; a declared @Export property still reads its String value.
// C# answers the same GET_NAMED in CSharpInstance::get (csharp_script.cpp:1522-1582): property trampoline -> Signal(id,
// name) -> Callable(id,name) -> _get; Kotlin answers it in siGet with the same signal-before-method order.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Signal

class MemberMetaStore : Node2D() {
    /** 2.14 — a declared property whose read must keep answering text once method/signal names also resolve. */
    @Export var label: String = "membermeta"

    fun kotlin_state(): String = "script=MemberMetaStore label=$label"

    /** 2.14 — zero arguments: the simplest handle; `holder.kotlin_hello` must answer a valid 0-arity Callable. */
    fun kotlin_hello(): String = "hello"

    /** 2.14 — two arguments, so the handle's get_argument_count() has a non-zero answer from the method list. */
    fun kotlin_add(left: Long, right: Long): Long = left + right

    /** 2.14 — a signal name read as an attribute must answer a real Signal, not a Callable. */
    @Signal fun kotlin_pinged(amount: Long) {}
}