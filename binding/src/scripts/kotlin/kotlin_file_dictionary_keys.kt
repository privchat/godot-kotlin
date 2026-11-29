package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Vector2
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
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return width && disjoint && nested && nil && floating && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_key_writes(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            if (!output.storeVar(mapOf<Any, String>(-1 to "negative", "1" to "text"))) return false
            val before = output.getPosition()
            val wrongKind = runCatching { output.storeVar(listOf(mapOf(Vector2(1.5, 2.5) to "unsupported"))) }.isFailure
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
            return wrongKind && duplicate && duplicateWidth && duplicateZeros && duplicateNan && output.getPosition() == before
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_key_reads(source: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        try {
            val refused = runCatching { input.getVar() }.isFailure
            return refused && input.getVar() == "tail"
        } finally {
            input.close()
            input.release()
        }
    }
}
