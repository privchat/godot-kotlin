package test.project

import godot.api.GodotError
import godot.api.Resource
import godot.scripting.Export

class KotlinFloat32Rows : Resource() {
    fun kotlin_state(): String = "script=Float32Rows"

    @Export(valueRowsInspector = true) var rows: List<List<Float>> = listOf(listOf(0.125f))
    @Export(valueRowsInspector = true) var strings: Map<String, List<Float>> = mapOf("original" to listOf(0.125f))
    @Export(valueRowsInspector = true) var integers: Map<Long, List<Float>> = mapOf(9L to listOf(0.125f))
    @Export(valueRowsInspector = true) var errors: Map<GodotError, List<Float>> =
        mapOf(GodotError.ERR_UNAVAILABLE to listOf(0.125f))

    @Export(valueRowsInspector = true) var nullableRows: List<List<Float?>> = listOf(listOf(null, 0.125f))
    @Export(valueRowsInspector = true) var nullableStrings: Map<String, List<Float?>> = mapOf("original" to listOf(null, 0.125f))
    @Export(valueRowsInspector = true) var nullableIntegers: Map<Long, List<Float?>> = mapOf(9L to listOf(null, 0.125f))
    @Export(valueRowsInspector = true) var nullableErrors: Map<GodotError, List<Float?>> =
        mapOf(GodotError.ERR_UNAVAILABLE to listOf(null, 0.125f))

    fun echo_rows(values: List<List<Float>>): List<List<Float>> = values
    fun echo_strings(values: Map<String, List<Float>>): Map<String, List<Float>> = values
    fun echo_integers(values: Map<Long, List<Float>>): Map<Long, List<Float>> = values
    fun echo_errors(values: Map<GodotError, List<Float>>): Map<GodotError, List<Float>> = values

    fun echo_nullable_rows(values: List<List<Float?>>): List<List<Float?>> = values
    fun echo_nullable_strings(values: Map<String, List<Float?>>): Map<String, List<Float?>> = values
    fun echo_nullable_integers(values: Map<Long, List<Float?>>): Map<Long, List<Float?>> = values
    fun echo_nullable_errors(values: Map<GodotError, List<Float?>>): Map<GodotError, List<Float?>> = values

    @Export(valueRowsInspector = true) var unsignedKeys: Map<ULong, List<Float>> =
        mapOf(18446744073709551615uL to listOf(0.125f))

    @Export(valueRowsInspector = true) var nullableUnsignedKeys: Map<ULong, List<Float?>> =
        mapOf(18446744073709551615uL to listOf(null, 0.125f))

    fun echo_unsigned_keys(values: Map<ULong, List<Float>>): Map<ULong, List<Float>> = values
    fun echo_nullable_unsigned_keys(values: Map<ULong, List<Float?>>): Map<ULong, List<Float?>> = values

    fun unsigned_lookup(key: Long): List<Float> = unsignedKeys[key.toULong()] ?: emptyList()

    fun invalid_return(): List<List<Float>> = listOf(listOf(Float.POSITIVE_INFINITY))
}
