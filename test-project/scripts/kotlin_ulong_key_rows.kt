package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinULongKeyRows : Resource() {
    fun kotlin_state(): String = "script=ULongKeyRows"

    @Export(exactInt64Inspector = true)
    var keyedRows: Map<ULong, List<ULong>> = mapOf(0uL to listOf(0uL), 18446744073709551615uL to listOf(9223372036854775808uL))

    fun echo_keyed_rows(rows: Map<ULong, List<ULong>>): Map<ULong, List<ULong>> = rows

    fun describe_keyed_rows(): String = keyedRows.entries.sortedBy { it.key }.joinToString(";") { (key, row) ->
        "$key:${row.joinToString(",")}"
    }
}
