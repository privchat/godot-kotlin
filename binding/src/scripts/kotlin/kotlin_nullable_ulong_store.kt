package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinNullableULongStore : Resource() {
    @Export(exactInt64Inspector = true) var optionalValues: List<ULong?> = listOf(null, 0uL, 9223372036854775807uL)
    @Export(exactInt64Inspector = true) var namedValues: Map<String, ULong?> = mapOf("unset" to null, "zero" to 0uL)
    @Export(exactInt64Inspector = true) var indexedValues: Map<Long, ULong?> = mapOf(9007199254740993L to null)
    @Export var emptyValues: List<ULong?> = listOf()
    @Export var nilValues: Map<String, ULong?> = mapOf("unset" to null)
    private var calls: Long = 0L

    fun kotlin_state(): String = "script=KotlinNullableULongStore"
    fun kotlin_values(values: List<ULong?>): List<ULong?> { calls += 1L; return values.reversed() }
    fun kotlin_names(values: Map<String, ULong?>): Map<String, ULong?> { calls += 1L; return values }
    fun kotlin_indices(values: Map<Long, ULong?>): Map<Long, ULong?> { calls += 1L; return values }
    fun kotlin_calls(): Long = calls
    fun kotlin_overflow_values(): List<ULong?> = listOf(null, 18446744073709551615uL)
    fun kotlin_overflow_names(): Map<String, ULong?> = mapOf("unset" to null, "overflow" to 18446744073709551615uL)
    fun kotlin_overflow_indices(): Map<Long, ULong?> = mapOf(0L to null, 1L to 18446744073709551615uL)
}
