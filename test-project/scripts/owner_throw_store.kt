// P5-301R — the uncaught-accessor negatives the X21 store cannot prove.
//
// OwnerBoundaryStore's getter catches its own refusal, so it never exercises what happens when a user accessor
// throws *out* of the native callback. This store arms a getter and a setter that throw uncaught, plus a signal
// closure whose post-closure reconcile reads the throwing getter back. siGet, siSet and the closure-channel
// reconcilePropertyLeases each run one of these; before the fix the throw unwound into a C function pointer and
// ended the process. The driver asserts the named report, the exit code and survival — not a crash.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.Signal

class OwnerThrowStore : Node2D() {
    @Export var label: String = "ownerthrow"

    private var armed = false
    private var closureRuns: Long = 0L

    // A reference-bearing export, so the property is in refBearingProperties and the reconcile reads it back through
    // this getter. The throw is uncaught: containing it is the callback's job, not the accessor's.
    @Export var badge: RefCounted? = null
        get() {
            if (armed) throw IllegalStateException("getter-boom")
            return field
        }

    // A plain String export: the generated write assigns through the author's setter, which throws when armed. The
    // throw is before `field = value`, so a refused write leaves the field exactly as it was.
    @Export var trigger: String = "idle"
        set(value) {
            if (armed) throw IllegalStateException("setter-boom")
            field = value
        }

    @Signal fun kotlin_ping(value: Long) {
        emitSignal(::kotlin_ping, value)
    }

    fun kotlin_arm(): String {
        armed = true
        return "armed"
    }

    fun kotlin_listen(): String {
        val connection = Godot.connect(this, "kotlin_ping", this) { value ->
            closureRuns += 1L
        }
        return "conn=$connection"
    }

    // A declaration line to break on while armed, so the debugger's member read runs the throwing getter.
    fun kotlin_pause(): String = "paused"

    // Reads no throwing accessor: label/armed/closureRuns/trigger are all safe, so the state channel answers even
    // while armed (trigger has a setter only, its default getter returns the field).
    fun kotlin_state(): String =
        "id=$instanceId script=OwnerThrowStore label=$label armed=$armed closureRuns=$closureRuns trigger=$trigger"
}