// #32 leak driver for scene/leak_probe.gd: the residue a game can actually leave behind, measured as residue.
//
// The clean sessions prove that a driver which frees everything exits quietly. That says nothing about a driver
// which does not, and a shipped game is written by people who forget. So every method here deliberately keeps a
// handle and never gives it back, and the driver decides by environment variable which of the three kinds of
// residue to leave:
//
//  * an object this binding *created* and nobody freed — the extension did its job, the user kept the node;
//  * a script instance whose owner was never freed, so `siFree` never runs and the binding is still holding a
//    reference on a `Script` resource at the moment it prints its own exit counters;
//  * a reference or a closure registered under such an instance — the ledger entries that A5 promised would be
//    settled by `siFree`, in the one situation where `siFree` does not arrive.
//
// Nothing here is a bug to fix in Kotlin: the point is what the *process* does at exit with the residue standing.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted

class LeakStore : GodotScript() {
    @Export var label: String = "leakstore"

    var made = 0L
    var freed = 0L
    var kept = 0L
    var given = 0L
    var connected = 0L
    var dropped = 0L
    var hits = 0L
    var total = 0L

    var orphans = mutableListOf<Node2D>()
    var refs = mutableListOf<RefCounted>()
    var connections = mutableListOf<Long>()

    // Creates a Sprite2D and hands back only a report: the caller never sees a wrapper it could free.
    fun kotlin_make_orphan(): String {
        val sprite = Godot.instantiate2D("Sprite2D")
        orphans.add(sprite)
        made = made + 1
        return "made=" + made + " id=" + sprite.instanceId + " alive=" + sprite.isAlive
    }

    // The cleanup half of the same action, kept separate so the control case can run it and the leak cases cannot.
    fun kotlin_drop_orphans(): String {
        for (sprite in orphans) {
            if (sprite.isAlive) {
                sprite.free()
                freed = freed + 1
            }
        }
        orphans.clear()
        return "freed=" + freed + " left=" + (made - freed)
    }

    // Takes a reference for this instance and never gives it back: only this instance's siFree could settle it.
    fun kotlin_keep_reference(): String {
        val settings = Godot.instantiateRef("LabelSettings", this)
        refs.add(settings)
        kept = kept + 1
        return "kept=" + kept + " count=" + settings.referenceCount + " owns=" + settings.ownsReference +
            " id=" + settings.instanceId
    }

    fun kotlin_release_all(): String {
        for (edge in refs) {
            if (edge.release()) {
                given = given + 1
            }
        }
        refs.clear()
        return "released=" + given + " left=" + (kept - given)
    }

    // Connects a closure to a signal on the caller's own node and leaves it connected.
    fun kotlin_keep_closure(target: Node, signal: String): String {
        val id = Godot.connect(target, signal, this) { v -> hits = hits + 1 ; total = total + v }
        connections.add(id)
        connected = connected + 1
        return "conn=" + id + " live=" + Godot.isConnected(id)
    }

    fun kotlin_disconnect_all(): String {
        for (id in connections) {
            if (Godot.disconnect(id)) {
                dropped = dropped + 1
            }
        }
        connections.clear()
        return "disconnected=" + dropped + " left=" + (connected - dropped)
    }

    // What this instance can still see of the residue it was asked to leave: the engine's own answers, read
    // through the wrappers it keeps by id. A leaked owner is the only reason any of these would still say true.
    fun kotlin_tail_witness(): String {
        var sprites = 0L
        for (sprite in orphans) {
            if (sprite.isAlive) {
                sprites = sprites + 1
            }
        }
        var alive = 0L
        var counts = 0L
        for (edge in refs) {
            if (edge.isAlive) {
                alive = alive + 1
                counts = counts + edge.referenceCount
            }
        }
        var live = 0L
        for (id in connections) {
            if (Godot.isConnected(id)) {
                live = live + 1
            }
        }
        return "sprites_alive=" + sprites + " refs_alive=" + alive + " refs_count=" + counts + " conns_live=" + live
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label made=$made freed=$freed kept=$kept given=$given connected=$connected dropped=$dropped hits=$hits total=$total"
    }
}
