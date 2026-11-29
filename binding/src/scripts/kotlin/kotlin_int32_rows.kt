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

    @Export(exactInt64Inspector = true) var requiredByteToByte: Map<Byte, Byte> = mapOf()
    fun echo_requiredByteToByte(v: Map<Byte, Byte>): Map<Byte, Byte> = v

    @Export(exactInt64Inspector = true) var optionalByteToByte: Map<Byte, Byte?> = mapOf()
    fun echo_optionalByteToByte(v: Map<Byte, Byte?>): Map<Byte, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredByteToUByte: Map<Byte, UByte> = mapOf()
    fun echo_requiredByteToUByte(v: Map<Byte, UByte>): Map<Byte, UByte> = v

    @Export(exactInt64Inspector = true) var optionalByteToUByte: Map<Byte, UByte?> = mapOf()
    fun echo_optionalByteToUByte(v: Map<Byte, UByte?>): Map<Byte, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredByteToShort: Map<Byte, Short> = mapOf()
    fun echo_requiredByteToShort(v: Map<Byte, Short>): Map<Byte, Short> = v

    @Export(exactInt64Inspector = true) var optionalByteToShort: Map<Byte, Short?> = mapOf()
    fun echo_optionalByteToShort(v: Map<Byte, Short?>): Map<Byte, Short?> = v

    @Export(exactInt64Inspector = true) var requiredByteToUShort: Map<Byte, UShort> = mapOf()
    fun echo_requiredByteToUShort(v: Map<Byte, UShort>): Map<Byte, UShort> = v

    @Export(exactInt64Inspector = true) var optionalByteToUShort: Map<Byte, UShort?> = mapOf()
    fun echo_optionalByteToUShort(v: Map<Byte, UShort?>): Map<Byte, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredByteToInt: Map<Byte, Int> = mapOf()
    fun echo_requiredByteToInt(v: Map<Byte, Int>): Map<Byte, Int> = v

    @Export(exactInt64Inspector = true) var optionalByteToInt: Map<Byte, Int?> = mapOf()
    fun echo_optionalByteToInt(v: Map<Byte, Int?>): Map<Byte, Int?> = v

    @Export(exactInt64Inspector = true) var requiredByteToUInt: Map<Byte, UInt> = mapOf()
    fun echo_requiredByteToUInt(v: Map<Byte, UInt>): Map<Byte, UInt> = v

    @Export(exactInt64Inspector = true) var optionalByteToUInt: Map<Byte, UInt?> = mapOf()
    fun echo_optionalByteToUInt(v: Map<Byte, UInt?>): Map<Byte, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredByteToULong: Map<Byte, ULong> = mapOf()
    fun echo_requiredByteToULong(v: Map<Byte, ULong>): Map<Byte, ULong> = v

    @Export(exactInt64Inspector = true) var optionalByteToULong: Map<Byte, ULong?> = mapOf()
    fun echo_optionalByteToULong(v: Map<Byte, ULong?>): Map<Byte, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToByte: Map<UByte, Byte> = mapOf()
    fun echo_requiredUByteToByte(v: Map<UByte, Byte>): Map<UByte, Byte> = v

    @Export(exactInt64Inspector = true) var optionalUByteToByte: Map<UByte, Byte?> = mapOf()
    fun echo_optionalUByteToByte(v: Map<UByte, Byte?>): Map<UByte, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToUByte: Map<UByte, UByte> = mapOf()
    fun echo_requiredUByteToUByte(v: Map<UByte, UByte>): Map<UByte, UByte> = v

    @Export(exactInt64Inspector = true) var optionalUByteToUByte: Map<UByte, UByte?> = mapOf()
    fun echo_optionalUByteToUByte(v: Map<UByte, UByte?>): Map<UByte, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToShort: Map<UByte, Short> = mapOf()
    fun echo_requiredUByteToShort(v: Map<UByte, Short>): Map<UByte, Short> = v

    @Export(exactInt64Inspector = true) var optionalUByteToShort: Map<UByte, Short?> = mapOf()
    fun echo_optionalUByteToShort(v: Map<UByte, Short?>): Map<UByte, Short?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToUShort: Map<UByte, UShort> = mapOf()
    fun echo_requiredUByteToUShort(v: Map<UByte, UShort>): Map<UByte, UShort> = v

    @Export(exactInt64Inspector = true) var optionalUByteToUShort: Map<UByte, UShort?> = mapOf()
    fun echo_optionalUByteToUShort(v: Map<UByte, UShort?>): Map<UByte, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToInt: Map<UByte, Int> = mapOf()
    fun echo_requiredUByteToInt(v: Map<UByte, Int>): Map<UByte, Int> = v

    @Export(exactInt64Inspector = true) var optionalUByteToInt: Map<UByte, Int?> = mapOf()
    fun echo_optionalUByteToInt(v: Map<UByte, Int?>): Map<UByte, Int?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToUInt: Map<UByte, UInt> = mapOf()
    fun echo_requiredUByteToUInt(v: Map<UByte, UInt>): Map<UByte, UInt> = v

    @Export(exactInt64Inspector = true) var optionalUByteToUInt: Map<UByte, UInt?> = mapOf()
    fun echo_optionalUByteToUInt(v: Map<UByte, UInt?>): Map<UByte, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredUByteToULong: Map<UByte, ULong> = mapOf()
    fun echo_requiredUByteToULong(v: Map<UByte, ULong>): Map<UByte, ULong> = v

    @Export(exactInt64Inspector = true) var optionalUByteToULong: Map<UByte, ULong?> = mapOf()
    fun echo_optionalUByteToULong(v: Map<UByte, ULong?>): Map<UByte, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredShortToByte: Map<Short, Byte> = mapOf()
    fun echo_requiredShortToByte(v: Map<Short, Byte>): Map<Short, Byte> = v

    @Export(exactInt64Inspector = true) var optionalShortToByte: Map<Short, Byte?> = mapOf()
    fun echo_optionalShortToByte(v: Map<Short, Byte?>): Map<Short, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredShortToUByte: Map<Short, UByte> = mapOf()
    fun echo_requiredShortToUByte(v: Map<Short, UByte>): Map<Short, UByte> = v

    @Export(exactInt64Inspector = true) var optionalShortToUByte: Map<Short, UByte?> = mapOf()
    fun echo_optionalShortToUByte(v: Map<Short, UByte?>): Map<Short, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredShortToShort: Map<Short, Short> = mapOf()
    fun echo_requiredShortToShort(v: Map<Short, Short>): Map<Short, Short> = v

    @Export(exactInt64Inspector = true) var optionalShortToShort: Map<Short, Short?> = mapOf()
    fun echo_optionalShortToShort(v: Map<Short, Short?>): Map<Short, Short?> = v

    @Export(exactInt64Inspector = true) var requiredShortToUShort: Map<Short, UShort> = mapOf()
    fun echo_requiredShortToUShort(v: Map<Short, UShort>): Map<Short, UShort> = v

    @Export(exactInt64Inspector = true) var optionalShortToUShort: Map<Short, UShort?> = mapOf()
    fun echo_optionalShortToUShort(v: Map<Short, UShort?>): Map<Short, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredShortToInt: Map<Short, Int> = mapOf()
    fun echo_requiredShortToInt(v: Map<Short, Int>): Map<Short, Int> = v

    @Export(exactInt64Inspector = true) var optionalShortToInt: Map<Short, Int?> = mapOf()
    fun echo_optionalShortToInt(v: Map<Short, Int?>): Map<Short, Int?> = v

    @Export(exactInt64Inspector = true) var requiredShortToUInt: Map<Short, UInt> = mapOf()
    fun echo_requiredShortToUInt(v: Map<Short, UInt>): Map<Short, UInt> = v

    @Export(exactInt64Inspector = true) var optionalShortToUInt: Map<Short, UInt?> = mapOf()
    fun echo_optionalShortToUInt(v: Map<Short, UInt?>): Map<Short, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredShortToULong: Map<Short, ULong> = mapOf()
    fun echo_requiredShortToULong(v: Map<Short, ULong>): Map<Short, ULong> = v

    @Export(exactInt64Inspector = true) var optionalShortToULong: Map<Short, ULong?> = mapOf()
    fun echo_optionalShortToULong(v: Map<Short, ULong?>): Map<Short, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToByte: Map<UShort, Byte> = mapOf()
    fun echo_requiredUShortToByte(v: Map<UShort, Byte>): Map<UShort, Byte> = v

    @Export(exactInt64Inspector = true) var optionalUShortToByte: Map<UShort, Byte?> = mapOf()
    fun echo_optionalUShortToByte(v: Map<UShort, Byte?>): Map<UShort, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToUByte: Map<UShort, UByte> = mapOf()
    fun echo_requiredUShortToUByte(v: Map<UShort, UByte>): Map<UShort, UByte> = v

    @Export(exactInt64Inspector = true) var optionalUShortToUByte: Map<UShort, UByte?> = mapOf()
    fun echo_optionalUShortToUByte(v: Map<UShort, UByte?>): Map<UShort, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToShort: Map<UShort, Short> = mapOf()
    fun echo_requiredUShortToShort(v: Map<UShort, Short>): Map<UShort, Short> = v

    @Export(exactInt64Inspector = true) var optionalUShortToShort: Map<UShort, Short?> = mapOf()
    fun echo_optionalUShortToShort(v: Map<UShort, Short?>): Map<UShort, Short?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToUShort: Map<UShort, UShort> = mapOf()
    fun echo_requiredUShortToUShort(v: Map<UShort, UShort>): Map<UShort, UShort> = v

    @Export(exactInt64Inspector = true) var optionalUShortToUShort: Map<UShort, UShort?> = mapOf()
    fun echo_optionalUShortToUShort(v: Map<UShort, UShort?>): Map<UShort, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToInt: Map<UShort, Int> = mapOf()
    fun echo_requiredUShortToInt(v: Map<UShort, Int>): Map<UShort, Int> = v

    @Export(exactInt64Inspector = true) var optionalUShortToInt: Map<UShort, Int?> = mapOf()
    fun echo_optionalUShortToInt(v: Map<UShort, Int?>): Map<UShort, Int?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToUInt: Map<UShort, UInt> = mapOf()
    fun echo_requiredUShortToUInt(v: Map<UShort, UInt>): Map<UShort, UInt> = v

    @Export(exactInt64Inspector = true) var optionalUShortToUInt: Map<UShort, UInt?> = mapOf()
    fun echo_optionalUShortToUInt(v: Map<UShort, UInt?>): Map<UShort, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredUShortToULong: Map<UShort, ULong> = mapOf()
    fun echo_requiredUShortToULong(v: Map<UShort, ULong>): Map<UShort, ULong> = v

    @Export(exactInt64Inspector = true) var optionalUShortToULong: Map<UShort, ULong?> = mapOf()
    fun echo_optionalUShortToULong(v: Map<UShort, ULong?>): Map<UShort, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredIntToByte: Map<Int, Byte> = mapOf()
    fun echo_requiredIntToByte(v: Map<Int, Byte>): Map<Int, Byte> = v

    @Export(exactInt64Inspector = true) var optionalIntToByte: Map<Int, Byte?> = mapOf()
    fun echo_optionalIntToByte(v: Map<Int, Byte?>): Map<Int, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredIntToUByte: Map<Int, UByte> = mapOf()
    fun echo_requiredIntToUByte(v: Map<Int, UByte>): Map<Int, UByte> = v

    @Export(exactInt64Inspector = true) var optionalIntToUByte: Map<Int, UByte?> = mapOf()
    fun echo_optionalIntToUByte(v: Map<Int, UByte?>): Map<Int, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredIntToShort: Map<Int, Short> = mapOf()
    fun echo_requiredIntToShort(v: Map<Int, Short>): Map<Int, Short> = v

    @Export(exactInt64Inspector = true) var optionalIntToShort: Map<Int, Short?> = mapOf()
    fun echo_optionalIntToShort(v: Map<Int, Short?>): Map<Int, Short?> = v

    @Export(exactInt64Inspector = true) var requiredIntToUShort: Map<Int, UShort> = mapOf()
    fun echo_requiredIntToUShort(v: Map<Int, UShort>): Map<Int, UShort> = v

    @Export(exactInt64Inspector = true) var optionalIntToUShort: Map<Int, UShort?> = mapOf()
    fun echo_optionalIntToUShort(v: Map<Int, UShort?>): Map<Int, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredIntToInt: Map<Int, Int> = mapOf()
    fun echo_requiredIntToInt(v: Map<Int, Int>): Map<Int, Int> = v

    @Export(exactInt64Inspector = true) var optionalIntToInt: Map<Int, Int?> = mapOf()
    fun echo_optionalIntToInt(v: Map<Int, Int?>): Map<Int, Int?> = v

    @Export(exactInt64Inspector = true) var requiredIntToUInt: Map<Int, UInt> = mapOf()
    fun echo_requiredIntToUInt(v: Map<Int, UInt>): Map<Int, UInt> = v

    @Export(exactInt64Inspector = true) var optionalIntToUInt: Map<Int, UInt?> = mapOf()
    fun echo_optionalIntToUInt(v: Map<Int, UInt?>): Map<Int, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredIntToULong: Map<Int, ULong> = mapOf()
    fun echo_requiredIntToULong(v: Map<Int, ULong>): Map<Int, ULong> = v

    @Export(exactInt64Inspector = true) var optionalIntToULong: Map<Int, ULong?> = mapOf()
    fun echo_optionalIntToULong(v: Map<Int, ULong?>): Map<Int, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToByte: Map<UInt, Byte> = mapOf()
    fun echo_requiredUIntToByte(v: Map<UInt, Byte>): Map<UInt, Byte> = v

    @Export(exactInt64Inspector = true) var optionalUIntToByte: Map<UInt, Byte?> = mapOf()
    fun echo_optionalUIntToByte(v: Map<UInt, Byte?>): Map<UInt, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToUByte: Map<UInt, UByte> = mapOf()
    fun echo_requiredUIntToUByte(v: Map<UInt, UByte>): Map<UInt, UByte> = v

    @Export(exactInt64Inspector = true) var optionalUIntToUByte: Map<UInt, UByte?> = mapOf()
    fun echo_optionalUIntToUByte(v: Map<UInt, UByte?>): Map<UInt, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToShort: Map<UInt, Short> = mapOf()
    fun echo_requiredUIntToShort(v: Map<UInt, Short>): Map<UInt, Short> = v

    @Export(exactInt64Inspector = true) var optionalUIntToShort: Map<UInt, Short?> = mapOf()
    fun echo_optionalUIntToShort(v: Map<UInt, Short?>): Map<UInt, Short?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToUShort: Map<UInt, UShort> = mapOf()
    fun echo_requiredUIntToUShort(v: Map<UInt, UShort>): Map<UInt, UShort> = v

    @Export(exactInt64Inspector = true) var optionalUIntToUShort: Map<UInt, UShort?> = mapOf()
    fun echo_optionalUIntToUShort(v: Map<UInt, UShort?>): Map<UInt, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToInt: Map<UInt, Int> = mapOf()
    fun echo_requiredUIntToInt(v: Map<UInt, Int>): Map<UInt, Int> = v

    @Export(exactInt64Inspector = true) var optionalUIntToInt: Map<UInt, Int?> = mapOf()
    fun echo_optionalUIntToInt(v: Map<UInt, Int?>): Map<UInt, Int?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToUInt: Map<UInt, UInt> = mapOf()
    fun echo_requiredUIntToUInt(v: Map<UInt, UInt>): Map<UInt, UInt> = v

    @Export(exactInt64Inspector = true) var optionalUIntToUInt: Map<UInt, UInt?> = mapOf()
    fun echo_optionalUIntToUInt(v: Map<UInt, UInt?>): Map<UInt, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredUIntToULong: Map<UInt, ULong> = mapOf()
    fun echo_requiredUIntToULong(v: Map<UInt, ULong>): Map<UInt, ULong> = v

    @Export(exactInt64Inspector = true) var optionalUIntToULong: Map<UInt, ULong?> = mapOf()
    fun echo_optionalUIntToULong(v: Map<UInt, ULong?>): Map<UInt, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredULongToByte: Map<ULong, Byte> = mapOf()
    fun echo_requiredULongToByte(v: Map<ULong, Byte>): Map<ULong, Byte> = v

    @Export(exactInt64Inspector = true) var optionalULongToByte: Map<ULong, Byte?> = mapOf()
    fun echo_optionalULongToByte(v: Map<ULong, Byte?>): Map<ULong, Byte?> = v

    @Export(exactInt64Inspector = true) var requiredULongToUByte: Map<ULong, UByte> = mapOf()
    fun echo_requiredULongToUByte(v: Map<ULong, UByte>): Map<ULong, UByte> = v

    @Export(exactInt64Inspector = true) var optionalULongToUByte: Map<ULong, UByte?> = mapOf()
    fun echo_optionalULongToUByte(v: Map<ULong, UByte?>): Map<ULong, UByte?> = v

    @Export(exactInt64Inspector = true) var requiredULongToShort: Map<ULong, Short> = mapOf()
    fun echo_requiredULongToShort(v: Map<ULong, Short>): Map<ULong, Short> = v

    @Export(exactInt64Inspector = true) var optionalULongToShort: Map<ULong, Short?> = mapOf()
    fun echo_optionalULongToShort(v: Map<ULong, Short?>): Map<ULong, Short?> = v

    @Export(exactInt64Inspector = true) var requiredULongToUShort: Map<ULong, UShort> = mapOf()
    fun echo_requiredULongToUShort(v: Map<ULong, UShort>): Map<ULong, UShort> = v

    @Export(exactInt64Inspector = true) var optionalULongToUShort: Map<ULong, UShort?> = mapOf()
    fun echo_optionalULongToUShort(v: Map<ULong, UShort?>): Map<ULong, UShort?> = v

    @Export(exactInt64Inspector = true) var requiredULongToInt: Map<ULong, Int> = mapOf()
    fun echo_requiredULongToInt(v: Map<ULong, Int>): Map<ULong, Int> = v

    @Export(exactInt64Inspector = true) var optionalULongToInt: Map<ULong, Int?> = mapOf()
    fun echo_optionalULongToInt(v: Map<ULong, Int?>): Map<ULong, Int?> = v

    @Export(exactInt64Inspector = true) var requiredULongToUInt: Map<ULong, UInt> = mapOf()
    fun echo_requiredULongToUInt(v: Map<ULong, UInt>): Map<ULong, UInt> = v

    @Export(exactInt64Inspector = true) var optionalULongToUInt: Map<ULong, UInt?> = mapOf()
    fun echo_optionalULongToUInt(v: Map<ULong, UInt?>): Map<ULong, UInt?> = v

    @Export(exactInt64Inspector = true) var requiredULongToULong: Map<ULong, ULong> = mapOf()
    fun echo_requiredULongToULong(v: Map<ULong, ULong>): Map<ULong, ULong> = v

    @Export(exactInt64Inspector = true) var optionalULongToULong: Map<ULong, ULong?> = mapOf()
    fun echo_optionalULongToULong(v: Map<ULong, ULong?>): Map<ULong, ULong?> = v

    @Export(exactInt64Inspector = true) var requiredLongToByte: Map<Long, Byte> = mapOf()
    fun echo_requiredLongToByte(v: Map<Long, Byte>): Map<Long, Byte> = v

    @Export(exactInt64Inspector = true) var requiredLongToUByte: Map<Long, UByte> = mapOf()
    fun echo_requiredLongToUByte(v: Map<Long, UByte>): Map<Long, UByte> = v

    @Export(exactInt64Inspector = true) var requiredLongToShort: Map<Long, Short> = mapOf()
    fun echo_requiredLongToShort(v: Map<Long, Short>): Map<Long, Short> = v

    @Export(exactInt64Inspector = true) var requiredLongToUShort: Map<Long, UShort> = mapOf()
    fun echo_requiredLongToUShort(v: Map<Long, UShort>): Map<Long, UShort> = v

    @Export(exactInt64Inspector = true) var requiredLongToInt: Map<Long, Int> = mapOf()
    fun echo_requiredLongToInt(v: Map<Long, Int>): Map<Long, Int> = v

    @Export(exactInt64Inspector = true) var requiredLongToUInt: Map<Long, UInt> = mapOf()
    fun echo_requiredLongToUInt(v: Map<Long, UInt>): Map<Long, UInt> = v

    @Export(exactInt64Inspector = true) var requiredLongToULong: Map<Long, ULong> = mapOf()
    fun echo_requiredLongToULong(v: Map<Long, ULong>): Map<Long, ULong> = v
}
