package test.project

import godot.scripting.GodotScript

class LazyFailedStore : GodotScript() {
    val captured by kotlin.lazy { this }

    private val witness: Long = LazyDebugWitness.failConstruction(this)

    fun kotlin_state(): String = "script=LazyFailedStore"
}
