package test.project

import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.GridMapReplace
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.registerGridMapCellReplacement
import godot.scripting.replaceSelectedGridMapCells
import godot.scripting.unregisterGridMapCellReplacement

@Tool
class KotlinGridMapReplacementProbe : Node() {
    private var action: Callable? = null
    private var registration = StringName("")
    private var calls = 0L
    private var written = 0L

    fun register_replacement(id: StringName, label: String): Boolean {
        if (action != null) return false
        val callback = Godot.makeCallableArgs(this, "grid-replacement") {
            calls++
            val result = replaceSelectedGridMapCells(0L, 7L, 3L, "Kotlin palette replacement")
            written = (result as? GridMapReplace.Replaced)?.written ?: -1L
        }
        if (!registerGridMapCellReplacement(id, label, callback)) {
            callback.release()
            return false
        }
        registration = id
        action = callback
        return true
    }

    fun unregister_replacement(): Boolean {
        val callback = action ?: return false
        val removed = unregisterGridMapCellReplacement(registration)
        callback.release()
        action = null
        return removed
    }

    fun replacement_calls(): Long = calls

    fun replacement_written(): Long = written
}
