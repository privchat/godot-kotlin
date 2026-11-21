package test.project

import godot.api.GodotError
import godot.api.Resource
import godot.scripting.Export

class KotlinNarrowRowKeys : Resource() {
    fun kotlin_state(): String = "script=KotlinNarrowRowKeys"

    @Export(exactInt64Inspector = true) var int16KeyLongRows: Map<Short, List<Long>> =
        mapOf((-32768).toShort() to listOf(9007199254740993L, -9223372036854775807L), 32767.toShort() to listOf())
    @Export(valueRowsInspector = true) var int16KeyTextRows: Map<Short, List<String?>> =
        mapOf((-32768).toShort() to listOf("雪", null, ""), 32767.toShort() to listOf())
    @Export(valueRowsInspector = true) var int16KeyUInt8Rows: Map<Short, List<UByte>> =
        mapOf((-32768).toShort() to listOf(0u, 255u), 32767.toShort() to listOf())
    @Export(exactInt64Inspector = true) var int16KeyEnumRows: Map<Short, List<GodotError?>> =
        mapOf((-32768).toShort() to listOf(GodotError.ERR_BUSY, null), 32767.toShort() to listOf())
    @Export(exactInt64Inspector = true) var uint16KeyLongRows: Map<UShort, List<Long>> =
        mapOf(32768u.toUShort() to listOf(9007199254740993L, -9223372036854775807L), 65535u.toUShort() to listOf())
    @Export(valueRowsInspector = true) var uint16KeyTextRows: Map<UShort, List<String?>> =
        mapOf(32768u.toUShort() to listOf("雪", null, ""), 65535u.toUShort() to listOf())
    @Export(valueRowsInspector = true) var uint16KeyUInt8Rows: Map<UShort, List<UByte>> =
        mapOf(32768u.toUShort() to listOf(0u, 255u), 65535u.toUShort() to listOf())
    @Export(exactInt64Inspector = true) var uint16KeyEnumRows: Map<UShort, List<GodotError?>> =
        mapOf(32768u.toUShort() to listOf(GodotError.ERR_BUSY, null), 65535u.toUShort() to listOf())

    fun kotlin_int16_key_long_rows(rows: Map<Short, List<Long>>): Map<Short, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int16_key_text_rows(rows: Map<Short, List<String?>>): Map<Short, List<String?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int16_key_uint8_rows(rows: Map<Short, List<UByte>>): Map<Short, List<UByte>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int16_key_enum_rows(rows: Map<Short, List<GodotError?>>): Map<Short, List<GodotError?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint16_key_long_rows(rows: Map<UShort, List<Long>>): Map<UShort, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint16_key_text_rows(rows: Map<UShort, List<String?>>): Map<UShort, List<String?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint16_key_uint8_rows(rows: Map<UShort, List<UByte>>): Map<UShort, List<UByte>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint16_key_enum_rows(rows: Map<UShort, List<GodotError?>>): Map<UShort, List<GodotError?>> =
        rows.mapValues { (_, row) -> row.reversed() }
}
