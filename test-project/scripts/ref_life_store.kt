// Reference responsibility driver for scene/ref_life_probe.gd (P5-325, matrix 6.1 参数/返回值寿命).
// The shared contract is deliberately read from the engine, not from this binding: the driver owns every object,
// captures its instance id, and asks GDScript's `is_instance_id_valid` (ObjectDB) whether it is still alive. The
// twin only reports reference counts and performs the hold/release moves, so the C# comparison measures the same
// oracle instead of two languages' private notions of validity.
//
// Kotlin's rule is borrow-by-default: a `RefCounted` parameter hands over a wrapper that does NOT own a reference,
// so keeping the wrapper in a field does not keep the object. Holding is explicit (`retainFor(this)`) and is
// registered against an owner; `release()` gives the reference back and the engine deletes the object on the spot.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.RefCounted

class RefLifeStore : GodotScript() {
    @Export var label: String = "reflife"

    var borrowed: RefCounted? = null
    var held: RefCounted? = null
    var edges = mutableListOf<RefCounted>()

    fun kotlin_borrow(target: RefCounted): String {
        borrowed = target
        return "count=" + target.referenceCount
    }

    fun kotlin_count(target: RefCounted): String {
        return "count=" + target.referenceCount
    }

    fun kotlin_hold(target: RefCounted): String {
        val kept = target.retainFor(this)
        held = kept
        return "count=" + kept.referenceCount
    }

    // The disposal entry point. Kotlin has no IDisposable; giving the owned reference back is the explicit move.
    fun kotlin_dispose(): String {
        val current = held
        if (current == null) {
            return "cleared=none"
        }
        held = null
        current.release()
        borrowed = null
        return "cleared=true"
    }

    // Creates, keeps and returns the same object, so the driver can read whether handing it back to the engine
    // added a reference of its own.
    fun kotlin_make(): RefCounted? {
        val created = Godot.instantiateRef("LabelSettings", this)
        held = created
        return created
    }

    fun kotlin_link(target: RefCounted): Long {
        edges.add(target.retainFor(this))
        return edges.size.toLong()
    }

    fun kotlin_unlink(): String {
        var died = 0
        for (edge in edges) {
            if (edge.release()) {
                died++
            }
        }
        edges.clear()
        return "edges_released=" + died
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label"
    }
}