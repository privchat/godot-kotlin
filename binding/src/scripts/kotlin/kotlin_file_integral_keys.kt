package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.Rect2i
import godot.scripting.Vector2i
import godot.scripting.Vector3i
import godot.scripting.Vector4i

class KotlinFileIntegralKeys : Node() {
    fun copy_dictionary(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val dictionary = try {
            input.getVar() as? Map<*, *> ?: return false
        } finally {
            input.close()
            input.release()
        }

        val pair = Vector2i(Int.MIN_VALUE, Int.MAX_VALUE)
        val triple = Vector3i(-1, 2, -3)
        val quad = Vector4i(4, -5, 6, -7)
        val rectangle = Rect2i(Vector2i(-8, 9), Vector2i(10, 11))
        val bools = dictionary["bools"] as? FileDictionarySnapshot ?: return false
        val geometry = (dictionary["nested"] as? List<*>)?.singleOrNull() as? FileDictionarySnapshot ?: return false
        val verified = dictionary[true] == "bool" && dictionary[1L] == "int" &&
            dictionary[pair] == "pair" && dictionary[triple] == "triple" &&
            dictionary[quad] == "quad" && dictionary[rectangle] == "rectangle" &&
            bools.keyType == VariantType.BOOL && bools.valueType == VariantType.VECTOR3I && bools[false] == triple &&
            geometry.keyType == VariantType.RECT2I && geometry.valueType == VariantType.VECTOR4I &&
            geometry[rectangle] == quad
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return verified && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }
}
