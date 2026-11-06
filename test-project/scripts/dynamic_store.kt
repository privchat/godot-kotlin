// Matrix 2.14 (P5-71) — a script's own `_get`/`_set`, GDScript's and C#'s dynamic-property hooks: names the class
// does not declare reach these two, `dyn_*` ones are kept in a map, and anything else is declined (null / false).
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.StringName

class DynamicStore : Node2D() {
    @Export var real: Long = 1

    private val bag = HashMap<String, Any?>()

    fun _get(property: StringName): Any? =
        if (property.text.startsWith("dyn_")) bag[property.text] ?: "unset" else null

    fun _set(property: StringName, value: Any?): Boolean {
        if (!property.text.startsWith("dyn_")) return false
        bag[property.text] = value
        return true
    }

    fun kotlin_bag(): String = bag.entries.sortedBy { it.key }.joinToString(",") { "${it.key}=${it.value}" }

    fun kotlin_state(): String = "script=DynamicStore real=$real bag=${kotlin_bag()}"
}
