// The same live script instance is available through its base and leaf types.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D

open class CrossTarget : Node2D() {
    @Export var power: Long = 10

    @Export var label: String = "target"

    var tag: String = "none"

    var hits: Long = 0

    override fun _ready() {
        power = 15
    }

    fun kotlin_attack(): String {
        hits += 1L
        return "target attacks for $power"
    }

    fun kotlin_buff(amount: Long): Long {
        power += amount
        return power
    }

    fun kotlin_hits(): Long = hits

    open fun kotlin_state(): String = "script=CrossTarget label=$label power=$power hits=$hits tag=$tag"
}