package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.FileDictionarySnapshot
import godot.scripting.PackedArray
import godot.scripting.StringName
import godot.scripting.Node

class KotlinFileDictionaryKeys : Node() {
    fun copy_dictionary(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val dictionary = try {
            input.getVar() as? Map<*, *> ?: return false
        } finally {
            input.close()
            input.release()
        }
        val width = dictionary[Long.MIN_VALUE] == "min" && dictionary[Long.MAX_VALUE] == "max"
        val disjoint = dictionary[7L] == "integer" && dictionary[7.0] == "decimal" && dictionary["7"] == "text"
        val nested = ((dictionary["nested"] as? List<*>)?.singleOrNull() as? Map<*, *>)?.get(-9L) == "inside"
        val nil = dictionary.containsKey(0L) && dictionary[0L] == null
        val floats = dictionary["floats"] as? FileDictionarySnapshot ?: return false
        val floating = floats.keyType == VariantType.FLOAT && floats.valueType == VariantType.STRING &&
            floats[1.0000000000000002] == "precision" && floats[0.0] == "zero" && floats[-0.0] == "zero" &&
            floats.containsKey(0.0) && floats.containsKey(-0.0) && floats[Double.NaN] == "nan" &&
            floats[Double.POSITIVE_INFINITY] == "positive" && floats[Double.NEGATIVE_INFINITY] == "negative" &&
            floats.keys.filterIsInstance<Double>().any { it.toRawBits() == Long.MIN_VALUE } &&
            floats.keys.filterIsInstance<Double>().any { it.toRawBits() == 0x7ff8000000000001L } &&
            dictionary.containsKey(0.0) && dictionary.containsKey(-0.0) && dictionary[0.0] == null
        val arrayKeys = dictionary["array_keys"] as? FileDictionarySnapshot ?: return false
        val ordered = ArrayDictionaryKey(listOf(1, "雪", ArrayDictionaryKey(listOf(9L)), PackedArray.int32(listOf(2L))))
        val typed = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().singleOrNull { it.elementType == VariantType.INT }
        val parent = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().firstOrNull { it == ordered }
        val nestedType = (parent?.elements?.getOrNull(2) as? ArrayDictionaryKey)?.elementType
        val arrays = arrayKeys.keyType == VariantType.ARRAY && arrayKeys.valueType == VariantType.STRING &&
            arrayKeys[ordered] == "ordered" && nestedType == VariantType.INT && typed == ArrayDictionaryKey(listOf(3L, 4L)) &&
            arrayKeys[typed] == "typed" && arrayKeys[ArrayDictionaryKey(listOf(1L, null))] == "integer" &&
            arrayKeys[ArrayDictionaryKey(listOf(1.0, null))] == "float" &&
            arrayKeys[ArrayDictionaryKey(listOf(0.0))] == "zero" &&
            arrayKeys[ArrayDictionaryKey(listOf("id"))] == "text" &&
            arrayKeys[ArrayDictionaryKey(listOf(StringName("id")))] == "name"
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return width && disjoint && nested && nil && floating && arrays && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_key_writes(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            val mutableSource = mutableListOf(1L, 2L)
            val key = ArrayDictionaryKey(mutableSource, VariantType.INT)
            mutableSource[0] = 99L
            (key.elements as? MutableList<Any?>)?.set(1, 99L)
            if (key.elements != listOf(1L, 2L)) return false
            if (!output.storeVar(mapOf<Any, String>(-1 to "negative", "1" to "text", key to "array"))) return false
            val before = output.getPosition()
            val wrongKind = runCatching { output.storeVar(listOf(mapOf(listOf(1L, 2L) to "unsupported"))) }.isFailure
            val duplicate = runCatching {
                output.storeVar(mapOf<Any, String>(1 to "narrow", 1L to "wide"))
            }.isFailure
            val duplicateWidth = runCatching {
                output.storeVar(mapOf<Any, String>(1.5f to "float", 1.5 to "double"))
            }.isFailure
            val duplicateZeros = runCatching {
                output.storeVar(mapOf<Any, String>(0.0 to "positive", -0.0 to "negative"))
            }.isFailure
            val duplicateNan = runCatching {
                output.storeVar(mapOf<Any, String>(Float.NaN to "single", Double.NaN to "double"))
            }.isFailure
            val sizeRefused = runCatching { ArrayDictionaryKey(List(257) { 0L }) }.isFailure
            val depthRefused = runCatching {
                var item = ArrayDictionaryKey(emptyList())
                repeat(4) { item = ArrayDictionaryKey(listOf(item)) }
            }.isFailure
            val invalidType = runCatching { ArrayDictionaryKey(listOf(1L), VariantType.STRING) }.isFailure
            val nanRefused = runCatching { ArrayDictionaryKey(listOf(Double.NaN)) }.isFailure
            return wrongKind && duplicate && duplicateWidth && duplicateZeros && duplicateNan &&
                sizeRefused && depthRefused && invalidType && nanRefused && output.getPosition() == before
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_key_reads(source: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        try {
            for (tail in listOf("compound", "nan", "oversize")) {
                if (!runCatching { input.getVar() }.isFailure || input.getVar() != tail) return false
            }
            return true
        } finally {
            input.close()
            input.release()
        }
    }
}
