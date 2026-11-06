// Matrix 1.15 (P5-146) — Object virtuals the engine calls on a script instance, each through its engine-side caller:
// `_to_string` (by `str(obj)` / `Object::to_string`), `_get_property_list` (by `Object::get_property_list`, which
// appends the script's entries to the class's own), and `_property_can_revert` / `_property_get_revert` (by
// `Object::property_can_revert` / `property_get_revert`, the pair the Inspector's revert arrow asks).
package test.project

import godot.scripting.GodotScript
import godot.scripting.StringName

class ObjectVirtuals : GodotScript() {
    var stringAsks = 0L
    var listAsks = 0L
    var revertAsks = 0L

    fun _to_string(): String {
        stringAsks++
        return "ObjectVirtuals(asked=$stringAsks)"
    }

    /** One extra property, as GDScript's `_get_property_list` returns it: an Array of property Dictionaries. */
    fun _get_property_list(): Any? {
        listAsks++
        return listOf(mapOf("name" to "kotlin_speed", "type" to 3L /* TYPE_FLOAT */, "usage" to 6L /* STORAGE|EDITOR */))
    }

    fun _property_can_revert(property: StringName): Boolean {
        revertAsks++
        return property.text == "kotlin_speed"
    }

    fun _property_get_revert(property: StringName): Any? = if (property.text == "kotlin_speed") 2.5 else null

    /**
     * P5-151 — `_validate_property`, with Kotlin's value semantics: the engine's entry arrives as a Map and the answer
     * is a changed copy (null leaves it). `editor_description` is hidden from the Inspector (STORAGE only) and gets a
     * hint string; `process_priority` is answered with a wrongly typed usage, which the binding refuses whole.
     */
    fun _validate_property(property: Any?): Any? {
        val entry = property as? Map<*, *> ?: return null
        return when (entry["name"]) {
            "editor_description" -> entry + mapOf("usage" to 2L /* PROPERTY_USAGE_STORAGE */, "hint_string" to "kotlin-validated")
            "process_priority" -> entry + mapOf("usage" to "not a number")
            else -> null
        }
    }

    fun kotlin_state(): String = "script=ObjectVirtuals strings=${stringAsks > 0} lists=${listAsks > 0} reverts=${revertAsks > 0}"
}
