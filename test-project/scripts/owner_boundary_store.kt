// X21 (P5-301) — the user-code boundaries that are not an ordinary method call.
//
// `siCall`, `siSet`, `siGet` and the signal closure each mount the running script instance, but three more entries
// reach the author's code without going through them:
//   * `KotlinScript.instance_state(id)` recomputes the state string through the author's `kotlin_state`, from the
//     class side, with no `ScriptInstanceData` in hand;
//   * the property reconcile that runs *after* a dispatch has returned, which reads each reference bearing export
//     back through the author's getter (`PropertyRefs.reconcile` → `property.read`).
// Both are outside the mount, so a reference counted property read inside them has no owner to take a lease for.
//
// The getter below is what makes the reconcile reachable: `reconcile` returns early on an empty property list, and
// a `get() = field` never asks the engine for anything. Reading `CollisionShape2D.shape` is the read that needs an
// owner, and `badge: RefCounted?` is what puts the property in `refBearingProperties` at all.
//
// Every read catches its own refusal. The reconcile after a closure runs outside any exception boundary, so an
// escaping exception would unwind into a C function pointer and end the process — the driver has to be able to
// assert the reason, not survive a crash.
package test.project

import godot.api.asCollisionShape2D
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.Signal

class OwnerBoundaryStore : Node2D() {
    @Export var label: String = "ownerboundary"

    private var colliderId: Long = 0L
    private var getterRuns: Long = 0L
    private var closureRuns: Long = 0L
    private var reads = mutableListOf<String>()

    @Export var badge: RefCounted? = null
        get() {
            getterRuns += 1L
            reads.add("getter:" + probe())
            return field
        }

    @Signal fun kotlin_ping(value: Long) {
        emitSignal(::kotlin_ping, value)
    }

    fun kotlin_arm(id: Long): String {
        colliderId = id
        return "armed=$id"
    }

    fun kotlin_listen(): String {
        val connection = Godot.connect(this, "kotlin_ping", this) { value ->
            closureRuns += 1L
            reads.add("closure:" + probe())
        }
        return "conn=$connection"
    }

    fun kotlin_read_now(): String = "direct:" + probe()

    private fun probe(): String {
        if (colliderId == 0L) {
            return "unarmed"
        }
        val collider = GodotObject.wrap(colliderId).asCollisionShape2D()
        return try {
            val shape = collider.shape
            if (shape == null) "shape=null" else "shape=owned"
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
    }

    fun kotlin_state(): String =
        "id=$instanceId script=OwnerBoundaryStore label=$label snapshot=" + probe() +
            " getterRuns=$getterRuns closureRuns=$closureRuns reads=" + reads.joinToString("|")
}