package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray

class KotlinPackedFileVariants : Node() {
    fun copy_variants(source: String, target: String): String {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return "read_failed"
        val snapshots = mutableListOf<Any?>()
        try {
            while (input.getPosition() < input.getLength()) snapshots.add(input.getVar())
        } finally {
            input.close()
            input.release()
        }

        val types = listOf(VariantType.PACKED_BYTE_ARRAY, VariantType.PACKED_INT32_ARRAY, VariantType.PACKED_INT64_ARRAY,
            VariantType.PACKED_FLOAT32_ARRAY, VariantType.PACKED_FLOAT64_ARRAY, VariantType.PACKED_STRING_ARRAY,
            VariantType.PACKED_VECTOR2_ARRAY, VariantType.PACKED_VECTOR3_ARRAY, VariantType.PACKED_COLOR_ARRAY,
            VariantType.PACKED_VECTOR4_ARRAY)
        val typed = snapshots.size == 13 && types.indices.all { index ->
            (snapshots[index] as? PackedArray)?.variantType == types[index]
        }
        val ordinary = snapshots.lastOrNull() is List<*> && snapshots.lastOrNull() !is PackedArray
        val dictionary = snapshots.getOrNull(11) as? Map<*, *> ?: return "missing_keys"
        val indexed = types.indices.all { index ->
            val key = snapshots[index] as? PackedArray ?: return@all false
            dictionary[key.asDictionaryKey()] == index.toLong()
        }
        val tiny = listOf(1L)
        val empty = emptyList<Long>()
        val typedKeys = dictionary["typed"] as? FileDictionarySnapshot ?: return "missing_typed_keys"
        val typedResult = typedKeys[PackedArray.int32(listOf(17L)).asDictionaryKey()] as? PackedArray
        val keys = indexed &&
            dictionary[PackedArray.bytes(tiny).asDictionaryKey()] == "bytes" &&
            dictionary[PackedArray.int32(tiny).asDictionaryKey()] == "int32" &&
            dictionary[PackedArray.int64(tiny).asDictionaryKey()] == "int64" &&
            dictionary[PackedArray.bytes(empty).asDictionaryKey()] == "empty_bytes" &&
            dictionary[PackedArray.int32(empty).asDictionaryKey()] == "empty_int32" &&
            dictionary[PackedArray.float32(listOf(0.0, Double.NaN)).asDictionaryKey()] == "float32_zeros" &&
            dictionary[PackedArray.float64(listOf(0.0, Double.NaN)).asDictionaryKey()] == "float64_zeros" &&
            dictionary[PackedArray.strings(listOf("雪", "", "alpha")).asDictionaryKey()] == 5L &&
            typedKeys.keyType == VariantType.PACKED_INT32_ARRAY && typedKeys.valueType == VariantType.PACKED_STRING_ARRAY &&
            typedResult?.variantType == VariantType.PACKED_STRING_ARRAY && typedResult == listOf("β")

        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return "write_failed"
        try {
            for (snapshot in snapshots) output.storeVar(snapshot)
        } finally {
            output.close()
            output.release()
        }
        return "typed=" + typed + " ordinary=" + ordinary + " keys=" + keys
    }

    fun debug_packed_dictionary_boundaries(): Boolean {
        val budgetEdge = mapOf(PackedArray.int32(List(63) { 1L }).asDictionaryKey() to 1L)
        val overItems = mapOf(PackedArray.int32(List(64) { 1L }).asDictionaryKey() to 2L)
        val overText = mapOf(PackedArray.strings(listOf("x".repeat(4097))).asDictionaryKey() to 3L)
        val invalidText = mapOf(PackedArray.strings(listOf("\uD800")).asDictionaryKey() to 4L)
        val rawPacked = mapOf(PackedArray.int32(listOf(1L)) to 5L)
        return budgetEdge.size == 1 && overItems.size == 1 && overText.size == 1 &&
            invalidText.size == 1 && rawPacked.size == 1
    }

    fun rejects_invalid_keys(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            val valid = PackedArray.strings(listOf("β")).asDictionaryKey()
            if (!output.storeVar(mapOf(valid to "kept"))) return false
            val position = output.getPosition()
            val rawList = runCatching { output.storeVar(mapOf(PackedArray.bytes(listOf(1L)) to "needs wrapper")) }.isFailure
            val byteRange = runCatching { PackedArray.bytes(listOf(256L)).asDictionaryKey() }.isFailure
            val integerRange = runCatching { PackedArray.int32(listOf(2147483648L)).asDictionaryKey() }.isFailure
            val a = PackedArray.float32(listOf(-0.0, Double.fromBits(0x7ff8000000000001L), 0.1)).asDictionaryKey()
            val b = PackedArray.float32(listOf(0.0, Double.NaN, 0.1f.toDouble())).asDictionaryKey()
            val aliases = a == b && a.hashCode() == b.hashCode()
            return rawList && byteRange && integerRange && aliases && output.getPosition() == position
        } finally {
            output.close()
            output.release()
        }
    }
}
