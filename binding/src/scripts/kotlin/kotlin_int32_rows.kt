package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinInt32Rows : Resource() {
    fun kotlin_state(): String = "script=Int32Rows"

    @Export(valueRowsInspector = true)
    var rows: List<List<Int>> = listOf(listOf(-2147483648, 2147483647), listOf())

    @Export(valueRowsInspector = true)
    var nullableRows: List<List<Int?>> = listOf(listOf(-2147483648, null, 2147483647), listOf())

    fun echo_rows(input: List<List<Int>>): List<List<Int>> = input
    fun echo_nullable_rows(input: List<List<Int?>>): List<List<Int?>> = input
    fun oversized_return(): List<List<Int>> = listOf(List(257) { it })
    @Export(valueRowsInspector = true)
    var unsignedRows: Map<ULong, List<Int>> = mapOf(18446744073709551615uL to listOf(-2147483648, 2147483647))

    @Export(valueRowsInspector = true)
    var unsignedNullableRows: Map<ULong, List<Int?>> = mapOf(18446744073709551615uL to listOf(-2147483648, null))

    fun echo_unsigned_rows(input: Map<ULong, List<Int>>): Map<ULong, List<Int>> = input
    fun echo_unsigned_nullable_rows(input: Map<ULong, List<Int?>>): Map<ULong, List<Int?>> = input
    fun unsigned_lookup(keyBits: Long): List<Int>? = unsignedRows[keyBits.toULong()]

    @Export(valueRowsInspector = true)
    var strictByte: List<List<Byte>> = listOf()
    fun echo_strictByte(input: List<List<Byte>>): List<List<Byte>> = input

    @Export(valueRowsInspector = true)
    var nullableByte: List<List<Byte?>> = listOf()
    fun echo_nullableByte(input: List<List<Byte?>>): List<List<Byte?>> = input

    @Export(valueRowsInspector = true)
    var strictUByte: List<List<UByte>> = listOf()
    fun echo_strictUByte(input: List<List<UByte>>): List<List<UByte>> = input

    @Export(valueRowsInspector = true)
    var nullableUByte: List<List<UByte?>> = listOf()
    fun echo_nullableUByte(input: List<List<UByte?>>): List<List<UByte?>> = input

    @Export(valueRowsInspector = true)
    var strictShort: List<List<Short>> = listOf()
    fun echo_strictShort(input: List<List<Short>>): List<List<Short>> = input

    @Export(valueRowsInspector = true)
    var nullableShort: List<List<Short?>> = listOf()
    fun echo_nullableShort(input: List<List<Short?>>): List<List<Short?>> = input

    @Export(valueRowsInspector = true)
    var strictUShort: List<List<UShort>> = listOf()
    fun echo_strictUShort(input: List<List<UShort>>): List<List<UShort>> = input

    @Export(valueRowsInspector = true)
    var nullableUShort: List<List<UShort?>> = listOf()
    fun echo_nullableUShort(input: List<List<UShort?>>): List<List<UShort?>> = input

    @Export(valueRowsInspector = true)
    var strictUInt: List<List<UInt>> = listOf()
    fun echo_strictUInt(input: List<List<UInt>>): List<List<UInt>> = input

    @Export(valueRowsInspector = true)
    var nullableUInt: List<List<UInt?>> = listOf()
    fun echo_nullableUInt(input: List<List<UInt?>>): List<List<UInt?>> = input

    @Export(exactInt64Inspector = true)
    var requiredByteKeys: Map<Byte, Long> = mapOf((-128).toByte() to -1L)
    fun echo_requiredByteKeys(input: Map<Byte, Long>): Map<Byte, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalByteKeys: Map<Byte, Long?> = mapOf((-128).toByte() to null)
    fun echo_optionalByteKeys(input: Map<Byte, Long?>): Map<Byte, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredUByteKeys: Map<UByte, Long> = mapOf(255u.toUByte() to -1L)
    fun echo_requiredUByteKeys(input: Map<UByte, Long>): Map<UByte, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalUByteKeys: Map<UByte, Long?> = mapOf(255u.toUByte() to null)
    fun echo_optionalUByteKeys(input: Map<UByte, Long?>): Map<UByte, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredShortKeys: Map<Short, Long> = mapOf((-32768).toShort() to -1L)
    fun echo_requiredShortKeys(input: Map<Short, Long>): Map<Short, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalShortKeys: Map<Short, Long?> = mapOf((-32768).toShort() to null)
    fun echo_optionalShortKeys(input: Map<Short, Long?>): Map<Short, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredUShortKeys: Map<UShort, Long> = mapOf(65535u.toUShort() to -1L)
    fun echo_requiredUShortKeys(input: Map<UShort, Long>): Map<UShort, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalUShortKeys: Map<UShort, Long?> = mapOf(65535u.toUShort() to null)
    fun echo_optionalUShortKeys(input: Map<UShort, Long?>): Map<UShort, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredIntKeys: Map<Int, Long> = mapOf(-2147483648 to -1L)
    fun echo_requiredIntKeys(input: Map<Int, Long>): Map<Int, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalIntKeys: Map<Int, Long?> = mapOf(-2147483648 to null)
    fun echo_optionalIntKeys(input: Map<Int, Long?>): Map<Int, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredUIntKeys: Map<UInt, Long> = mapOf(4294967295u to -1L)
    fun echo_requiredUIntKeys(input: Map<UInt, Long>): Map<UInt, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalUIntKeys: Map<UInt, Long?> = mapOf(4294967295u to null)
    fun echo_optionalUIntKeys(input: Map<UInt, Long?>): Map<UInt, Long?> = input

    @Export(exactInt64Inspector = true)
    var requiredULongKeys: Map<ULong, Long> = mapOf(18446744073709551615uL to -1L)
    fun echo_requiredULongKeys(input: Map<ULong, Long>): Map<ULong, Long> = input

    @Export(exactInt64Inspector = true)
    var optionalULongKeys: Map<ULong, Long?> = mapOf(18446744073709551615uL to null)
    fun echo_optionalULongKeys(input: Map<ULong, Long?>): Map<ULong, Long?> = input
}
