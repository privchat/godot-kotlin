package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinUnsignedIntegralRows : Resource() {
    fun kotlin_state(): String = "script=UnsignedIntegralRows"

    @Export(exactInt64Inspector = true)
    var signed: Map<ULong, List<Long>> = mapOf(18446744073709551615uL to listOf(9007199254740993L), 0uL to listOf())

    @Export(exactInt64Inspector = true)
    var nullableSigned: Map<ULong, List<Long?>> = mapOf(18446744073709551615uL to listOf(9007199254740993L, null))

    @Export(valueRowsInspector = true)
    var bounded: Map<ULong, List<UInt>> = mapOf(18446744073709551615uL to listOf(4294967295u), 0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableBounded: Map<ULong, List<UInt?>> = mapOf(18446744073709551615uL to listOf(4294967295u, null))

    fun echo_signed(input: Map<ULong, List<Long>>): Map<ULong, List<Long>> = input
    fun echo_nullable_signed(input: Map<ULong, List<Long?>>): Map<ULong, List<Long?>> = input
    fun echo_bounded(input: Map<ULong, List<UInt>>): Map<ULong, List<UInt>> = input
    fun echo_nullable_bounded(input: Map<ULong, List<UInt?>>): Map<ULong, List<UInt?>> = input
    fun lookup_signed(keyBits: Long): List<Long> = signed[keyBits.toULong()].orEmpty()
    fun lookup_bounded(keyBits: Long): List<UInt> = bounded[keyBits.toULong()].orEmpty()
}
