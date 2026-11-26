package test.project

import godot.api.GodotError
import godot.api.ImageFormatLoader
import godot.api.Resource
import godot.scripting.Export

class KotlinDoubleRowMaps : Resource() {
    fun kotlin_state(): String = "script=KotlinDoubleRowMaps"

    @Export(valueRowsInspector = true) var namedDoubleRows: Map<String, List<Double>> =
        mapOf("row" to listOf(0.125, 1.0000000000000002), "" to listOf())
    @Export(valueRowsInspector = true) var namedNullableDoubleRows: Map<String, List<Double?>> =
        mapOf("row" to listOf(0.125, null, 1.0000000000000002), "" to listOf())
    @Export(valueRowsInspector = true) var indexedDoubleRows: Map<Long, List<Double>> =
        mapOf(9007199254740993L to listOf(0.125, 1.0000000000000002), 0L to listOf())
    @Export(valueRowsInspector = true) var indexedNullableDoubleRows: Map<Long, List<Double?>> =
        mapOf(9007199254740993L to listOf(0.125, null, 1.0000000000000002), 0L to listOf())
    @Export(valueRowsInspector = true) var enumDoubleRows: Map<GodotError, List<Double>> =
        mapOf(GodotError.ERR_BUSY to listOf(0.125, 1.0000000000000002), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var enumNullableDoubleRows: Map<GodotError, List<Double?>> =
        mapOf(GodotError.ERR_BUSY to listOf(0.125, null, 1.0000000000000002), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var flagsDoubleRows: Map<ImageFormatLoader.LoaderFlags, List<Double>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0.125, 1.0000000000000002), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var flagsNullableDoubleRows: Map<ImageFormatLoader.LoaderFlags, List<Double?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0.125, null, 1.0000000000000002), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())

    @Export(valueRowsInspector = true) var unsignedDoubleRows: Map<ULong, List<Double>> =
        mapOf(18446744073709551615uL to listOf(1.0000000000000002), 0uL to listOf())
    @Export(valueRowsInspector = true) var unsignedNullableDoubleRows: Map<ULong, List<Double?>> =
        mapOf(9223372036854775808uL to listOf(1.0000000000000002, null), 0uL to listOf())

    fun kotlin_unsigned_double_rows(rows: Map<ULong, List<Double>>): Map<ULong, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_unsigned_nullable_double_rows(rows: Map<ULong, List<Double?>>): Map<ULong, List<Double?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun unsigned_double_lookup(key: Long): List<Double> = unsignedDoubleRows.getValue(key.toULong())

    fun kotlin_named_double_rows(rows: Map<String, List<Double>>): Map<String, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_named_nullable_double_rows(rows: Map<String, List<Double?>>): Map<String, List<Double?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_indexed_double_rows(rows: Map<Long, List<Double>>): Map<Long, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_indexed_nullable_double_rows(rows: Map<Long, List<Double?>>): Map<Long, List<Double?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_enum_double_rows(rows: Map<GodotError, List<Double>>): Map<GodotError, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_enum_nullable_double_rows(rows: Map<GodotError, List<Double?>>): Map<GodotError, List<Double?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_flags_double_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Double>>): Map<ImageFormatLoader.LoaderFlags, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_flags_nullable_double_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Double?>>): Map<ImageFormatLoader.LoaderFlags, List<Double?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_nonfinite_double_rows(): Map<Long, List<Double>> = mapOf(1L to listOf(Double.POSITIVE_INFINITY))

}
