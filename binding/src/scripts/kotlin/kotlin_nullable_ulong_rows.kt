package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinNullableULongRows : Resource() {
    fun kotlin_state(): String = "script=KotlinNullableULongRows"

    @Export(exactInt64Inspector = true) var rows: List<List<ULong?>> =
        listOf(listOf(null, 18446744073709551615uL), listOf())
    @Export(exactInt64Inspector = true) var namedRows: Map<String, List<ULong?>> =
        mapOf("default" to listOf(9223372036854775808uL, null))
    @Export(exactInt64Inspector = true) var keyedRows: Map<ULong, List<ULong?>> =
        mapOf(0uL to listOf(null, 0uL), 18446744073709551615uL to listOf(9223372036854775808uL, null))

    fun echo_rows(value: List<List<ULong?>>): List<List<ULong?>> = value
    fun echo_named_rows(value: Map<String, List<ULong?>>): Map<String, List<ULong?>> = value
    fun echo_keyed_rows(value: Map<ULong, List<ULong?>>): Map<ULong, List<ULong?>> = value

    fun describe_rows(): String = rows.joinToString(";") { it.joinToString(",") }
    fun describe_named_rows(): String = namedRows.entries.sortedBy { it.key }.joinToString(";") {
        "${it.key}:${it.value.joinToString(",")}"
    }
    fun describe_keyed_rows(): String = keyedRows.entries.sortedBy { it.key }.joinToString(";") {
        "${it.key}:${it.value.joinToString(",")}"
    }
}
