// Fault-injection script for scene/fault_probe.gd (M2-C exception-boundary acceptance).
// Both faults are armed only while the harness exports GODOT_KOTLIN_FAULT, so every other driver —
// including phase1l, which attaches and queries every deployed script — sees an ordinary class here.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript
import kotlinx.cinterop.get
import platform.posix.getenv

class FaultProbe : GodotScript() {
    @Export var level: Long = 1

    var mode = kotlin_fault_mode()
    var boom: Long = if (mode == "ctor") "ctor-boom".toLong() else 0L

    fun kotlin_state(): String {
        if (mode == "state") {
            return "state-boom".toLong().toString()
        }
        return "id=$instanceId script=$scriptName level=$level mode=$mode boom=$boom"
    }

    fun kotlin_ping(): String {
        if (mode == "method") {
            return "method-boom".toLong().toString()
        }
        return "pong-fault"
    }

    /**
     * Reads the harness switch: 1 = constructor fault, 2 = state channel, 3 = method call.
     *
     * It has to come from the process environment because a constructor cannot see an `@Export` value — the
     * engine sets stored properties only after `_instance_create` returns — and the script subset has no
     * command-line, file or character-literal access, so the first byte is compared against its ASCII code.
     */
    fun kotlin_fault_mode(): String {
        val armed = getenv("GODOT_KOTLIN_FAULT") ?: return ""
        return when (armed[0L]) {
            49.toByte() -> "ctor"
            50.toByte() -> "state"
            51.toByte() -> "method"
            else -> ""
        }
    }
}
