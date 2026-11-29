package test.project

import godot.api.FileAccess
import godot.api.VariantType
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
        val typed = snapshots.size == 12 && types.indices.all { index ->
            (snapshots[index] as? PackedArray)?.variantType == types[index]
        }
        val ordinary = snapshots.lastOrNull() is List<*> && snapshots.lastOrNull() !is PackedArray

        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return "write_failed"
        try {
            for (snapshot in snapshots) output.storeVar(snapshot)
        } finally {
            output.close()
            output.release()
        }
        return "typed=" + typed + " ordinary=" + ordinary
    }
}
