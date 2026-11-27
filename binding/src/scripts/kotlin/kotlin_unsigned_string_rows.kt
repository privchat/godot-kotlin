package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinUnsignedStringRows : Resource() {
    fun kotlin_state(): String = "script=UnsignedStringRows"

    @Export(valueRowsInspector = true)
    var text: Map<ULong, List<String>> = mapOf(0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableText: Map<ULong, List<String?>> = mapOf(0uL to listOf())

    fun echo_text(input: Map<ULong, List<String>>): Map<ULong, List<String>> = input
    fun echo_nullable_text(input: Map<ULong, List<String?>>): Map<ULong, List<String?>> = input
    fun lookup_text(keyBits: Long): List<String>? = text[keyBits.toULong()]
}
