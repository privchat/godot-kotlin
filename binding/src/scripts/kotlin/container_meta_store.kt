// P5-318 — matrix 1.10 (container API: Array<T>/Dictionary as method boundary types) parity, source.
//
// The C# reference (parity/csharp-reference/scripts/ContainerMetaStore.cs) declares the same methods over
// Godot.Collections.Array<long>/Dictionary<string,long>; the shared driver container_meta_probe.gd reads them back
// through the engine's real method-metadata path (Script.get_script_method_list / Callable.get_argument_count) and
// real dispatch (Object.call) in BOTH the Kotlin project and the official .NET reference project. Nothing here reads
// a language-private ledger.
//
// What is shared with C# (asserted in the driver): a List<Long>/List<String> parameter and a List<Long>/
// Map<String,Long> return publish Variant type ARRAY(28)/DICTIONARY(27) with hint=PROPERTY_HINT_NONE(0) and an empty
// hint_string, flags=METHOD_FLAGS_DEFAULT, and the element values round-trip (sum/scale/total/tally, empty included).
// Kotlin publishes the container type code but no element hint at the method boundary (KotlinScriptMethods.kt:214-219,
// 262-269); C# hardcodes the same hint=0/"" for every method arg/return (ScriptMethodsGenerator.cs:359-376). The
// declared source type is the language difference: Kotlin takes List<T>/Map<K,V> directly, while C# silently drops a
// List<T> method (MarshalUtils.cs:88-249 + ExtensionMethods.cs:338-344) and must use Godot.Collections containers.
package test.project

import godot.api.GodotError
import godot.scripting.Export
import godot.scripting.Node2D

class ContainerMetaStore : Node2D() {
    /** 1.10 — a declared property whose read keeps answering text beside the container methods. */
    @Export var label: String = "containermeta"

    fun kotlin_state(): String = "script=ContainerMetaStore label=$label"

    /** 1.10 — List<Long> in, Long out: the ARRAY parameter type code and the element sum round-trip. */
    fun kotlin_sum(items: List<Long>): Long {
        var total = 0L
        for (item in items) total += item
        return total
    }

    /** 1.10 — List<Long> in and out, plus an INT factor: ARRAY/INT args and an ARRAY return. */
    fun kotlin_scale(items: List<Long>, factor: Long): List<Long> {
        val out = mutableListOf<Long>()
        for (item in items) out.add(item * factor)
        return out
    }

    /** 1.10 — Map<String,Long> in, Long out: the DICTIONARY parameter type code and the value sum. */
    fun kotlin_total(values: Map<String, Long>): Long {
        var total = 0L
        for (entry in values) total += entry.value
        return total
    }

    /** 1.10 — List<String> in, Map<String,Long> out: an ARRAY arg and a DICTIONARY return, counted per key. */
    fun kotlin_tally(items: List<String>): Map<String, Long> {
        val out = mutableMapOf<String, Long>()
        for (item in items) {
            val previous = out[item]
            out[item] = if (previous == null) 1L else previous + 1L
        }
        return out
    }

    private var groupCalls = 0L

    fun kotlin_exact_groups(groups: Map<String, Map<Long, Long?>>): Map<String, Map<Long, Long?>> {
        groupCalls++
        return groups
    }

    fun kotlin_named_int64_groups(groups: Map<String, Map<Long, Long>>): Map<String, Map<Long, Long>> = groups

    fun kotlin_indexed_nullable_int64_groups(groups: Map<Long, Map<Long, Long?>>): Map<Long, Map<Long, Long?>> = groups

    fun kotlin_indexed_int64_groups(groups: Map<Long, Map<Long, Long>>): Map<Long, Map<Long, Long>> = groups

    fun kotlin_named_ulong_groups(groups: Map<String, Map<ULong, ULong>>): Map<String, Map<ULong, ULong>> = groups

    fun kotlin_named_nullable_ulong_groups(groups: Map<String, Map<ULong, ULong?>>): Map<String, Map<ULong, ULong?>> =
        groups

    fun kotlin_indexed_ulong_groups(groups: Map<Long, Map<ULong, ULong>>): Map<Long, Map<ULong, ULong>> = groups

    fun kotlin_indexed_nullable_ulong_groups(groups: Map<Long, Map<ULong, ULong?>>): Map<Long, Map<ULong, ULong?>> =
        groups

    fun kotlin_unsigned_key_groups(groups: Map<ULong, Map<ULong, ULong>>): Map<ULong, Map<ULong, ULong>> = groups

    fun kotlin_unsigned_key_nullable_groups(groups: Map<ULong, Map<ULong, ULong?>>): Map<ULong, Map<ULong, ULong?>> =
        groups

    fun group_string_long_ulong_nonnull(groups: Map<String, Map<Long, ULong>>): Map<String, Map<Long, ULong>> = groups

    fun group_string_long_ulong_nullable(groups: Map<String, Map<Long, ULong?>>): Map<String, Map<Long, ULong?>> = groups

    fun group_string_ulong_long_nonnull(groups: Map<String, Map<ULong, Long>>): Map<String, Map<ULong, Long>> = groups

    fun group_string_ulong_long_nullable(groups: Map<String, Map<ULong, Long?>>): Map<String, Map<ULong, Long?>> = groups

    fun group_long_long_ulong_nonnull(groups: Map<Long, Map<Long, ULong>>): Map<Long, Map<Long, ULong>> = groups

    fun group_long_long_ulong_nullable(groups: Map<Long, Map<Long, ULong?>>): Map<Long, Map<Long, ULong?>> = groups

    fun group_long_ulong_long_nonnull(groups: Map<Long, Map<ULong, Long>>): Map<Long, Map<ULong, Long>> = groups

    fun group_long_ulong_long_nullable(groups: Map<Long, Map<ULong, Long?>>): Map<Long, Map<ULong, Long?>> = groups

    fun group_ulong_long_long_nonnull(groups: Map<ULong, Map<Long, Long>>): Map<ULong, Map<Long, Long>> = groups

    fun group_ulong_long_long_nullable(groups: Map<ULong, Map<Long, Long?>>): Map<ULong, Map<Long, Long?>> = groups

    fun group_ulong_long_ulong_nonnull(groups: Map<ULong, Map<Long, ULong>>): Map<ULong, Map<Long, ULong>> = groups

    fun group_ulong_long_ulong_nullable(groups: Map<ULong, Map<Long, ULong?>>): Map<ULong, Map<Long, ULong?>> = groups

    fun group_ulong_ulong_long_nonnull(groups: Map<ULong, Map<ULong, Long>>): Map<ULong, Map<ULong, Long>> = groups

    fun group_ulong_ulong_long_nullable(groups: Map<ULong, Map<ULong, Long?>>): Map<ULong, Map<ULong, Long?>> = groups

    fun kotlin_unsigned_index_order(groups: Map<ULong, Map<ULong, ULong>>): String {
        val first = groups.keys.minOrNull() ?: return ""
        val last = groups.keys.maxOrNull() ?: return ""
        val key = groups[last]?.keys?.maxOrNull() ?: return ""
        return "$first|$last|$key:${groups[last]?.get(key)}"
    }

    fun kotlin_ulong_group_order(groups: Map<String, Map<ULong, ULong>>): String {
        val entries = groups["wide"] ?: return ""
        val first = entries.keys.minOrNull() ?: return ""
        val last = entries.keys.maxOrNull() ?: return ""
        return "$first:${entries[first]}|$last:${entries[last]}"
    }

    fun kotlin_group_calls(): Long = groupCalls

    fun kotlin_oversized_groups(): Map<String, Map<Long, Long?>> =
        mapOf("oversized" to (0L..256L).associateWith { it })

    fun kotlin_int32_dictionary_keys(rows: Map<Int, List<Long>>): Map<Int, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint32_dictionary_keys(rows: Map<UInt, List<Long>>): Map<UInt, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_double_array_rows(rows: List<List<Double>>): List<List<Double>> =
        rows.map { it.reversed() }

    fun kotlin_int8_dictionary_keys(rows: Map<Byte, List<Long>>): Map<Byte, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint8_dictionary_keys(rows: Map<UByte, List<Long>>): Map<UByte, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int16_dictionary_keys(rows: Map<Short, List<Long>>): Map<Short, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint16_dictionary_keys(rows: Map<UShort, List<Long>>): Map<UShort, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_enum_key_rows(rows: Map<GodotError, List<Long>>): Map<GodotError, List<Long>> =
        rows.mapValues { it.value.toList() }

    @Export(valueRowsInspector = true) var enumDoubleRows: Map<GodotError, List<Double>> =
        mapOf(GodotError.ERR_UNAVAILABLE to listOf(0.125))

    fun kotlin_enum_key_double_rows(rows: Map<GodotError, List<Double>>): Map<GodotError, List<Double>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_enum_key_text_rows(rows: Map<GodotError, List<String>>): Map<GodotError, List<String>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_int32_rows(rows: Map<GodotError, List<Int>>): Map<GodotError, List<Int>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_uint32_rows(rows: Map<GodotError, List<UInt>>): Map<GodotError, List<UInt>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_int16_rows(rows: Map<GodotError, List<Short>>): Map<GodotError, List<Short>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_uint16_rows(rows: Map<GodotError, List<UShort>>): Map<GodotError, List<UShort>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_int8_rows(rows: Map<GodotError, List<Byte>>): Map<GodotError, List<Byte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_key_uint8_rows(rows: Map<GodotError, List<UByte>>): Map<GodotError, List<UByte>> =
        rows.mapValues { (_, row) -> row.asReversed() }
}
