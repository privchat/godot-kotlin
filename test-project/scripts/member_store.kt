// Attribute-channel driver for scene/member_probe.gd (B2 — `obj.method_name` has to answer a real handle).
//
// Why these methods exist at all: `store.kotlin_hello` in GDScript is one GET_NAMED opcode, and for an extension
// script `Object::get` asks the script instance and stops as soon as the answer is false. The engine's own
// "that name is a method, here is a Callable" branch lives on the *native* path, which only knows ClassDB members,
// so a Kotlin method used to be reachable as `store.call("kotlin_hello")` and unreachable as `store.kotlin_hello` —
// the second spelling being the one a C# game writes everywhere. Each declaration below exists to measure one
// consequence of giving that attribute a value:
//  * [kotlin_hello] and [kotlin_add] — zero arguments and two, because `get_argument_count()` on the handle has to
//    answer both from the published method list rather than from a guess.
//  * [kotlin_describe] and [kotlin_invoke] — the handle comes back *into* Kotlin as a declared `Callable` parameter
//    and is called from inside the script, which is what a game does when it stores a callback.
//  * [kotlin_doubled] — the target of that call, and the only proof the body really ran: it records what it saw.
//  * [kotlin_on_ping] — the handler the driver connects through the signal's attribute form, so the emission has to
//    arrive at a method reached by name rather than by a `connect(String)` call.
//  * [label] — a declared property, whose read must keep answering text now that one more name resolves.
//
// Nothing here keeps a reference: every handle the driver gets is the engine's own `(object, method)` pair, and the
// one that crosses into Kotlin is a borrow released when that call returns.
package test.project

import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.GodotScript
import godot.scripting.Signal

class MemberStore : GodotScript() {
    @Export var label: String = "memberstore"

    var calls = 0L
    var lastResult = -1L
    var pings = 0L
    var lastPing = -1L
    var lastHandle = ""

    /** Zero arguments — the simplest handle there is. */
    fun kotlin_hello(): String {
        calls = calls + 1L
        return "hello"
    }

    /** Two arguments, so the handle's `get_argument_count()` has a non-zero answer to give. */
    fun kotlin_add(left: Long, right: Long): Long {
        calls = calls + 1L
        return left + right
    }

    /** What a handle looks like from inside the script that was handed it. */
    fun kotlin_describe(handle: Callable): String {
        calls = calls + 1L
        lastHandle = "valid=" + handle.isValid() + " borrowed=" + handle.isBorrowed
        return lastHandle
    }

    /** Calls the handle it is given — the same method GDScript reached by attribute, reached from inside. */
    fun kotlin_invoke(handle: Callable, amount: Long): String {
        calls = calls + 1L
        val called = handle.call(amount)
        return "called=" + called + " saw=" + lastResult
    }

    /** The target of [kotlin_invoke]: records its doubled argument so the caller can prove the body ran. */
    fun kotlin_doubled(amount: Long): String {
        calls = calls + 1L
        lastResult = amount * 2L
        return "doubled=" + lastResult
    }

    /** Arrives at through a connection made from the signal's attribute form and a method handle. */
    fun kotlin_on_ping(amount: Long): String {
        pings = pings + 1L
        lastPing = amount
        return "ping=" + amount
    }

    @Signal fun kotlin_pinged(amount: Long) {
        emitSignal(::kotlin_pinged, amount)
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label calls=$calls saw=$lastResult " +
            "pings=$pings ping=$lastPing handle=$lastHandle"
    }
}
