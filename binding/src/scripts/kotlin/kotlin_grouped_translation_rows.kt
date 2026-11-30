package test.project

import godot.api.Resource
import godot.api.Translation
import godot.scripting.Export
import godot.scripting.PackedStringArray
import godot.scripting.StringName

class KotlinGroupedTranslationRows : Resource() {
    @Export var messages: Map<String, List<PackedStringArray>> = mapOf()

    fun echo_messages(input: Map<String, List<PackedStringArray>>): Map<String, List<PackedStringArray>> = input

    fun apply_locale(target: Translation, locale: String, index: Int): Boolean {
        val row = messages[locale]?.getOrNull(index)?.values ?: return false
        if (row.size != 2 || row.any(String::isEmpty)) return false
        target.locale = locale
        target.addMessage(StringName("Save"), StringName(row[0]), StringName("menu"))
        target.addMessage(StringName("Quit"), StringName(row[1]), StringName("menu"))
        return true
    }

    fun invalid_messages(): Map<String, List<PackedStringArray>> =
        mapOf("nul" to listOf(PackedStringArray(listOf("bad\u0000text"))))

    fun oversized_messages(): Map<String, List<PackedStringArray>> =
        mapOf("too_many" to listOf(PackedStringArray(List(4097) { "" })))
}
