package test.project

import godot.api.Resource
import godot.api.Translation
import godot.scripting.Export
import godot.scripting.PackedStringArray
import godot.scripting.StringName

class KotlinNamedFlatPackedStrings : Resource() {
    @Export var plurals: Map<StringName, PackedStringArray> = mapOf()

    fun echo_plurals(input: Map<StringName, PackedStringArray>): Map<StringName, PackedStringArray> = input

    fun apply_plural(target: Translation, message: StringName, context: StringName): Boolean {
        val forms = plurals[message]?.values ?: return false
        if (forms.isEmpty() || forms.any(String::isEmpty)) return false
        target.addPluralMessage(message, forms, context)
        return true
    }

    fun invalid_plurals(): Map<StringName, PackedStringArray> =
        mapOf(StringName("invalid") to PackedStringArray(listOf("a\u0000b")))
}
