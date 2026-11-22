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
}
