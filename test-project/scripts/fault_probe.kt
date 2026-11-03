// Fault-injection script for scene/fault_probe.gd (M2-C exception-boundary acceptance).
// Both faults are armed only while the harness exports GODOT_KOTLIN_FAULT, so every other driver —
// including phase1l, which attaches and queries every deployed script — sees an ordinary class here.
//
// Mode 4 is a different kind of armed: it does not throw, it reads address 0x1000. An exception that unwinds
// out of the C boundary is caught by `userBoundary` and becomes a refusal; a wild read is a memory fault and
// becomes a crash. That crash is the input the release symbolication pass (docs/M2_SCRIPT_LANGUAGE_ABI.md
// §5vigintisex) needs: a frame address inside this dylib, which only the deployed `.dSYM` can turn back into
// `test.project.FaultProbe#kotlin_ping`.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript
import kotlinx.cinterop.ByteVar
import kotlinx.cinterop.get
import kotlinx.cinterop.toCPointer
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
        if (mode == "crash") {
            return kotlin_crash()
        }
        return "pong-fault"
    }

    /**
     * Reads one byte from the first page after null, which no process maps.
     *
     * The address is a constant so the crash report's `KERN_INVALID_ADDRESS at 0x1000` identifies this frame,
     * and the read is written as pointer arithmetic rather than a null dereference because Kotlin's own null
     * check would raise a catchable exception instead of faulting.
     */
    private fun kotlin_crash(): String {
        val page = 0x1000L.toCPointer<ByteVar>() ?: return "no-pointer"
        return page[0L].toString()
    }

    /**
     * Reads the harness switch: 1 = constructor fault, 2 = state channel, 3 = method call, 4 = memory fault.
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
            52.toByte() -> "crash"
            else -> ""
        }
    }
}
