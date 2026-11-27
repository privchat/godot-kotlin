package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinUnsignedBooleanRows : Resource() {
    fun kotlin_state(): String = "script=UnsignedBooleanRows"

    @Export(valueRowsInspector = true)
    var flags: Map<ULong, List<Boolean>> = mapOf(0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableFlags: Map<ULong, List<Boolean?>> = mapOf(0uL to listOf())

    fun echo_flags(input: Map<ULong, List<Boolean>>): Map<ULong, List<Boolean>> = input
    fun echo_nullable_flags(input: Map<ULong, List<Boolean?>>): Map<ULong, List<Boolean?>> = input
    fun lookup_flags(keyBits: Long): List<Boolean>? = flags[keyBits.toULong()]
}
