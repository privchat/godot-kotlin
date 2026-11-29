package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node

class KotlinFileDictionaryTypes : Node() {
    fun copy_dictionary(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val (top, container) = try {
            val header = input.getVar() as? FileDictionarySnapshot ?: return false
            val list = input.getVar() as? List<*> ?: return false
            header to list
        } finally {
            input.close()
            input.release()
        }
        val integers = container.getOrNull(0) as? FileDictionarySnapshot ?: return false
        val empty = container.getOrNull(1) as? FileDictionarySnapshot ?: return false
        val nested = (container.getOrNull(2) as? Map<*, *>)?.get("nested") as? FileDictionarySnapshot ?: return false
        val keyOnly = container.getOrNull(3) as? FileDictionarySnapshot ?: return false
        val valueOnly = container.getOrNull(4) as? FileDictionarySnapshot ?: return false
        val verified = top.keyType == VariantType.INT && top.valueType == VariantType.STRING && top[-7L] == "example" &&
            integers.keyType == VariantType.INT && integers.valueType == VariantType.STRING &&
            integers[-7L] == "example" && empty.keyType == VariantType.STRING && empty.valueType == VariantType.BOOL &&
            empty.isEmpty() && nested.keyType == VariantType.STRING && nested.valueType == VariantType.FLOAT &&
            nested["value"] == 0.75 && keyOnly.keyType == VariantType.INT && keyOnly.valueType == VariantType.NIL &&
            keyOnly.containsKey(-3L) && keyOnly[-3L] == null &&
            valueOnly.keyType == VariantType.NIL && valueOnly.valueType == VariantType.INT && valueOnly[5L] == -2L

        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return verified && output.storeVar(top) && output.storeVar(container)
        } finally {
            output.close()
            output.release()
        }
    }
}
