// P5-324 — matrix 6.2 (script swap / reclaim): the SECOND incarnation, paired with SwapStoreB.cs. It deliberately
// spells the SAME member names as SwapStoreA with different answers, because that is what makes the swap observable:
// a handle formed while A was mounted must answer "hello-b" afterwards, and the exported defaults read back through
// Object.get must be B's rather than A's. `power` starts at 20 and `_ready` would set 25, so a read of 20 after the
// swap is the proof that the engine did not re-run the lifecycle override on an already-tree'd node.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D

class SwapStoreB : Node2D() {
    @Export var label: String = "beta"

    @Export var power: Long = 20

    var hits: Long = 0

    override fun _ready() {
        power = 25
    }

    fun kotlin_hello(): String {
        hits += 1L
        return "hello-b"
    }

    fun kotlin_state(): String = "script=SwapStoreB label=$label power=$power hits=$hits"

    fun kotlin_plain(x: Long): Long = x * 2
}