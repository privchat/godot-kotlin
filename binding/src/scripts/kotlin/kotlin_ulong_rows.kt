package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinULongRows : Resource() {
    fun kotlin_state(): String = "script=ULongRows"

    @Export(exactInt64Inspector = true) var rows: List<List<ULong>> = listOf(listOf(0uL, 18446744073709551615uL), listOf())
    @Export(exactInt64Inspector = true) var namedRows: Map<String, List<ULong>> = mapOf("defaults" to listOf(9223372036854775808uL))

    fun echo_rows(input: List<List<ULong>>): List<List<ULong>> = input

    fun echo_named_rows(input: Map<String, List<ULong>>): Map<String, List<ULong>> = input

    fun describe_named_rows(): String = namedRows["values"].orEmpty().joinToString(",")

    fun oversized_return(): List<List<ULong>> = listOf(List(257) { it.toULong() })
}
