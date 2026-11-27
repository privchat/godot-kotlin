package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinUnsignedNarrowRows : Resource() {
    fun kotlin_state(): String = "script=UnsignedNarrowRows"

    @Export(valueRowsInspector = true)
    var byteRows: Map<ULong, List<Byte>> = mapOf(18446744073709551615uL to listOf(127), 0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableByteRows: Map<ULong, List<Byte?>> = mapOf(18446744073709551615uL to listOf(127, null))

    @Export(valueRowsInspector = true)
    var uByteRows: Map<ULong, List<UByte>> = mapOf(18446744073709551615uL to listOf(255u), 0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableUByteRows: Map<ULong, List<UByte?>> = mapOf(18446744073709551615uL to listOf(255u, null))

    @Export(valueRowsInspector = true)
    var shortRows: Map<ULong, List<Short>> = mapOf(18446744073709551615uL to listOf(32767), 0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableShortRows: Map<ULong, List<Short?>> = mapOf(18446744073709551615uL to listOf(32767, null))

    @Export(valueRowsInspector = true)
    var uShortRows: Map<ULong, List<UShort>> = mapOf(18446744073709551615uL to listOf(65535u), 0uL to listOf())

    @Export(valueRowsInspector = true)
    var nullableUShortRows: Map<ULong, List<UShort?>> = mapOf(18446744073709551615uL to listOf(65535u, null))

    fun echo_byteRows(input: Map<ULong, List<Byte>>): Map<ULong, List<Byte>> = input
    fun echo_nullable_byteRows(input: Map<ULong, List<Byte?>>): Map<ULong, List<Byte?>> = input
    fun lookup_byteRows(keyBits: Long): List<Byte> = byteRows[keyBits.toULong()].orEmpty()
    fun echo_uByteRows(input: Map<ULong, List<UByte>>): Map<ULong, List<UByte>> = input
    fun echo_nullable_uByteRows(input: Map<ULong, List<UByte?>>): Map<ULong, List<UByte?>> = input
    fun lookup_uByteRows(keyBits: Long): List<UByte> = uByteRows[keyBits.toULong()].orEmpty()
    fun echo_shortRows(input: Map<ULong, List<Short>>): Map<ULong, List<Short>> = input
    fun echo_nullable_shortRows(input: Map<ULong, List<Short?>>): Map<ULong, List<Short?>> = input
    fun lookup_shortRows(keyBits: Long): List<Short> = shortRows[keyBits.toULong()].orEmpty()
    fun echo_uShortRows(input: Map<ULong, List<UShort>>): Map<ULong, List<UShort>> = input
    fun echo_nullable_uShortRows(input: Map<ULong, List<UShort?>>): Map<ULong, List<UShort?>> = input
    fun lookup_uShortRows(keyBits: Long): List<UShort> = uShortRows[keyBits.toULong()].orEmpty()
}
