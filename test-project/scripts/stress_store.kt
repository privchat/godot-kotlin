// Stress driver for scene/stress_probe.gd (A5: repeated create and destroy must leave nothing behind).
//
// Each round runs the three lifecycles a turn-based game repeats thousands of times — spawn a node and free it,
// take a RefCounted reference and release it, connect a closure and disconnect it — through the public script API
// only. The driver then compares the engine's ledgers *before and after* the loop, so a leak shows up as a delta
// that never returns to zero rather than as a comment about how careful the code looks.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node

class StressStore : GodotScript() {
    @Export var label: String = "stressstore"

    var rounds = 0L
    var nodes = 0L
    var refs = 0L
    var refsDied = 0L
    var conns = 0L
    var hits = 0L
    var total = 0L
    var host: Node? = null

    /** The node whose script signal every round connects to; kept as a wrapper, read by id at call time. */
    fun kotlin_host(target: Node): String {
        host = target
        return "hosted=" + target.isAlive
    }

    /**
     * One full lifecycle. Deliberately unbalanced on purpose in [kotlin_open] instead: this method must leave the
     * ledger exactly where it found it, which is what makes a per-round delta the interesting measurement.
     */
    fun kotlin_round(seed: Long): String {
        val node = Godot.instantiate2D("Node2D")
        nodes = nodes + 1
        val ref = Godot.instantiateRef("LabelSettings", this)
        refs = refs + 1
        var connection = -1L
        val emitter = host
        if (emitter != null) {
            connection = Godot.connect(emitter, "kotlin_damaged", this) { value -> hits = hits + 1 ; total = total + value + seed }
            conns = conns + 1
            Godot.callConnection(connection, seed)
        }
        if (ref.release()) {
            refsDied = refsDied + 1
        }
        if (connection >= 0) {
            Godot.disconnect(connection)
        }
        node.free()
        rounds = rounds + 1
        return "rounds=" + rounds + " connection=" + connection + " alive=" + node.isAlive
    }

    /** Connects [count] closures and gives up none of them: the answer is the owner's, and the driver frees it. */
    fun kotlin_open(count: Long): String {
        var opened = 0L
        val emitter = host
        while (opened < count && emitter != null) {
            val connection = Godot.connect(emitter, "kotlin_damaged", this) { value -> hits = hits + 1 ; total = total + value }
            if (connection < 0) {
                return "opened=" + opened + " refused=true"
            }
            conns = conns + 1
            opened = opened + 1
        }
        return "opened=" + opened + " host=" + (if (emitter == null) "none" else "set")
    }

    /** Frees a node it created itself, so a Kotlin-side failure is a Kotlin error rather than a crash. */
    fun kotlin_orphans(times: Long): String {
        var index = 0L
        var stale = 0
        while (index < times) {
            val orphan = Godot.instantiate("Node2D")
            orphan.free()
            if (orphan.isAlive) {
                stale = stale + 1
            }
            index = index + 1
        }
        return "orphans=" + times + " stale=" + stale
    }

    fun kotlin_totals(): String = "rounds=" + rounds + " nodes=" + nodes + " refs=" + refs + " died=" + refsDied + " conns=" + conns + " hits=" + hits + " total=" + total

    fun kotlin_reset(): String {
        rounds = 0
        nodes = 0
        refs = 0
        refsDied = 0
        conns = 0
        hits = 0
        total = 0
        return "reset=true"
    }

    fun kotlin_state(): String {
        return "id=" + instanceId + " script=" + scriptName + " label=" + label + " rounds=" + rounds + " conns=" + conns + " hits=" + hits + " total=" + total
    }
}
