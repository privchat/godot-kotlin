package defect_probe

import godot.scripting.*

class DefectProbeStore : GodotScript() {
    fun kotlin_state(): String = "script=DefectProbeStore"

    fun kotlin_create_resource(): RefCounted {
        return Godot.instantiateRef("RefCounted", this)
    }

    fun kotlin_try_instantiate_wrong_class(): String {
        return try {
            Godot.instantiateRef("Node2D", this)
            "UNEXPECTED: should have thrown"
        } catch (e: Throwable) {
            "ERROR: ${e.message}"
        }
    }
}
