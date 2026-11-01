// A5 thread-handover driver for scene/thread_ref.gd: references taken on a WorkerThreadPool thread for an
// owner whose script instance is alive on the main thread, and the two ways such a reference leaves the ledger
// — given back on either thread, or collected by siFree when nobody gives it back.
//
// The cases deliberately split "who took it" from "who returns it": the same wrapper is created off-thread and
// released from the main thread (and the other way round), because that handover is the part the earlier
// drivers only assumed.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.RefCounted

class ThreadRefStore : GodotScript() {
    @Export var label: String = "threadrefstore"

    var rounds = 0L
    var workerDied = 0L
    var kept = 0L
    var returned = 0L
    var leaked = 0L
    var held = mutableListOf<RefCounted>()

    // Runs on a worker thread. It creates and drops a resource of its own, so no object owned by the main
    // thread is touched while the main thread is still running.
    fun kotlin_worker_round(seed: Long): String {
        val ref = Godot.instantiateRef("LabelSettings", this)
        val born = ref.referenceCount
        val owns = ref.ownsReference
        var died = 0L
        if (ref.release()) {
            died = 1L
        }
        workerDied = workerDied + died
        rounds = rounds + 1
        return "rounds=" + rounds + " seed=" + seed + " born=" + born + " owns=" + owns + " died=" + died + " alive=" + ref.isAlive
    }

    // Takes one reference for this instance from whatever thread calls it, and keeps the wrapper alive so the
    // main thread can be the one that gives the reference back.
    fun kotlin_hold(target: RefCounted): String {
        val owned = target.retainFor(this)
        held.add(owned)
        kept = kept + 1
        return "count=" + owned.referenceCount + " id=" + owned.instanceId + " held=" + held.size
    }

    // Gives every held reference back on the calling thread. Answers how many of them killed the object here.
    fun kotlin_return_all(): String {
        var count = 0L
        var died = 0L
        for (edge in held) {
            var fell = 0L
            if (edge.release()) {
                fell = 1L
            }
            died = died + fell
            count = count + 1
        }
        held.clear()
        returned = returned + count
        return "released=" + count + " died_here=" + died
    }

    // Takes a reference and never gives it back: only the owner's siFree can settle this entry.
    fun kotlin_keep(target: RefCounted): String {
        val owned = target.retainFor(this)
        leaked = leaked + 1
        return "count=" + owned.referenceCount + " left_held=true"
    }

    fun kotlin_alive(id: Long): Boolean {
        return Godot.isAlive(id)
    }

    fun kotlin_totals(): String {
        return "rounds=" + rounds + " worker_died=" + workerDied + " kept=" + kept + " returned=" + returned + " leaked=" + leaked + " held=" + held.size
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label held=${held.size} kept=$kept"
    }
}
