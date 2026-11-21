package test.project

import godot.api.Resource
import godot.scripting.Export

class KotlinDoubleRows : Resource() {
    fun kotlin_state(): String = "script=KotlinDoubleRows"

    @Export(valueRowsInspector = true) var exactRows: List<List<Double>> =
        listOf(listOf(0.1, -2.25, 1.25e100), listOf())
    @Export(valueRowsInspector = true) var nullableRows: List<List<Double?>> =
        listOf(listOf(null, 2.2250738585072014e-308), listOf())

    fun kotlin_reverse_exact_rows(rows: List<List<Double>>): List<List<Double>> =
        rows.map { it.reversed() }

    fun kotlin_reverse_nullable_rows(rows: List<List<Double?>>): List<List<Double?>> =
        rows.map { it.reversed() }

    fun kotlin_nonfinite_rows(): List<List<Double>> = listOf(listOf(Double.POSITIVE_INFINITY))

    fun kotlin_oversized_rows(): List<List<Double?>> = List(257) { listOf(null) }
}
