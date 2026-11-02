// Signal-emission driver for scene/signal_probe.gd (#43 — A3 arity gap: a signal carried more than one argument).
//
// Every method here *is* a signal declaration: `@Signal fun name(...)` both publishes the signal to the engine
// (through the generated table) and emits it, so the driver reaches the emission path by calling the method.
// That pairing is the point — the same declaration the engine lists is the reference `emitSignal` takes, which is
// where the arity and the parameter types are checked.
//
// Three shapes a one-argument signal could never show:
//  * **arity** — zero, two, four. `Object::emit_signalp` forwards the emitter argument array without consulting
//    the declaration, so nothing below the compiler would have caught a mismatch.
//  * **mixed types** — INT, STRING, BOOL and FLOAT in one emission, each written into a Variant of its own.
//  * **object arguments** — a Node2D and a RefCounted. Both cross as instance ids, and the RefCounted case is the
//    one where the id alone is not enough: the engine `Variant(Object)` constructor runs `init_ref()` for a
//    reference counted object (core/variant/variant.cpp:2541-2549), so the driver reads `get_reference_count()`
//    before and after the emission to prove the snapshot neither loses nor keeps a reference.
//
// `kotlin_emit_dead` is the refusal path and deliberately catches its own exception: an emission whose object
// argument is already freed answers `sig_emit_refused` rather than quietly becoming a `null` argument, which would
// make a use-after-free ordering bug look like a successful emission.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.Signal

class SignalStore : GodotScript() {
    @Export var label: String = "signalstore"

    @Signal fun kotlin_bare() {
        emitSignal(::kotlin_bare)
    }

    @Signal fun kotlin_pair(amount: Long, extra: Long) {
        emitSignal(::kotlin_pair, amount, extra)
    }

    /** The four scalar spellings in one emission, in the order the declaration lists them. */
    @Signal fun kotlin_mixed(amount: Long, source: String, crit: Boolean, ratio: Double) {
        emitSignal(::kotlin_mixed, amount, source, crit, ratio)
    }

    @Signal fun kotlin_targeted(target: Node2D, amount: Long) {
        emitSignal(::kotlin_targeted, target, amount)
    }

    @Signal fun kotlin_refers(resource: RefCounted, amount: Long) {
        emitSignal(::kotlin_refers, resource, amount)
    }

    /** Declared, never connected — the signal the unheard case below emits. */
    @Signal fun kotlin_solo(amount: Long) {
        emitSignal(::kotlin_solo, amount)
    }

    /**
     * A declared signal with nothing connected to it.
     *
     * The engine answers `ERR_UNAVAILABLE` here — the same code it answers for a signal no script declares — and
     * an unlistened signal is not a failure, so this lands in `sig_emit_quiet` instead of `sig_emits`. A driver
     * that only asserted `sig_emits` would read a silent success as nothing happening at all.
     */
    fun kotlin_emit_unheard(): String {
        emitSignal(::kotlin_solo, 7L)
        return "unheard"
    }

    /** Emits at an object argument that died between the creation and the emission. */
    fun kotlin_emit_dead(): String {
        val ghost = Godot.instantiate2D("Node2D")
        val ghostId = ghost.instanceId
        ghost.free()
        var answer = "emitted"
        try {
            emitSignal(::kotlin_targeted, ghost, 3L)
        } catch (failure: Throwable) {
            answer = "refused"
        }
        return answer + " ghost=" + ghostId
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label"
    }
}
