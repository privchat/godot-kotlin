package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.*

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
        val floating = dictionary["floating"] as? Map<*, *> ?: return false
        val v2 = Vector2(0.1, -2.25)
        val v3 = Vector3(3.5, -4.25, 5.125)
        val v4 = Vector4(-1.125, 0.25, 2.5, 4.0)
        val rect = Rect2(-2.5, 3.25, 6.5, 4.25)
        val color = Color(1.5, -0.25, 0.125, 0.5)
        val quaternion = Quaternion(0.125, 0.25, -0.5, 0.875)
        val plane = Plane(0.25, 1.0, -0.5, 2.75)
        val bounds = AABB(1.5, -2.5, 3.5, 4.25, 5.5, 6.75)
        val transform2D = Transform2D(1.5, 0.125, -0.5, 2.0, 3.25, 4.75)
        val basis = Basis(Vector3(1.25, 0.5, 0.0), Vector3(0.0, 2.5, 0.25), Vector3(0.5, -0.125, 3.0))
        val transform3D = Transform3D(basis, Vector3(1.5, 2.25, -3.75))
        val projection = Projection(v4, Vector4(1.0, 2.0, 3.0, 4.0), Vector4(5.0, 6.0, 7.0, 8.0), Vector4(9.0, 10.0, 11.0, 12.0))
        val typed = dictionary["float_typed"] as? FileDictionarySnapshot ?: return false
        val zero = Vector2(0.0, 4.5)
        val copiedMath = floating.size == 12 && floating[v2] == "v2" && floating[v3] == "v3" &&
            floating[v4] == "v4" && floating[rect] == "rect" && floating[color] == "color" &&
            floating[quaternion] == "quat" && floating[plane] == "plane" && floating[bounds] == "aabb" &&
            floating[transform2D] == "t2" && floating[basis] == "basis" && floating[transform3D] == "t3" &&
            floating[projection] == "projection" && typed.keyType == VariantType.VECTOR2 && typed.valueType == VariantType.RECT2 &&
            typed[zero] == rect && typed.containsKey(Vector2(-0.0, 4.5)) && typed[Vector2(Double.NaN, 7.0)] == rect
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return verified && copiedMath && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }

    fun debug_floating_dictionary_boundaries(): Boolean {
        val distinct = linkedMapOf<Any, Long>(
            Vector2(0.1, 1.0) to 1L, Vector2(0.0, 1.0) to 2L, Vector3(0.0, 1.0, 0.0) to 3L,
        )
        val roundedAlias = linkedMapOf(Vector2(0.1, 1.0) to 1L, Vector2(0.1f.toDouble(), 1.0) to 2L)
        val signedZeroAlias = linkedMapOf(Rect2(0.0, 0.0, 2.0, 3.0) to 1L, Rect2(-0.0, 0.0, 2.0, 3.0) to 2L)
        val overflow = mapOf(Vector3(1e100, 0.0, 0.0) to 4L)
        val nanKey = mapOf(Vector2(Double.NaN, 0.0) to 5L)
        return distinct.size == 3 && roundedAlias.size == 2 && signedZeroAlias.size == 2 &&
            overflow.size == 1 && nanKey.size == 1
    }

    fun rejects_duplicate_math_keys(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            if (!output.storeVar(mapOf(Vector2(1.25, 2.5) to "initial"))) return false
            val position = output.getPosition()
            val precision = runCatching {
                output.storeVar(mapOf(Vector2(0.1, 1.0) to "literal", Vector2(0.1f.toDouble(), 1.0) to "rounded"))
            }.isFailure
            val signedZero = runCatching {
                output.storeVar(mapOf(Color(0.0, 1.0, 2.0, 0.5) to "plus", Color(-0.0, 1.0, 2.0, 0.5) to "minus"))
            }.isFailure
            return precision && signedZero && output.getPosition() == position
        } finally {
            output.close()
            output.release()
        }
    }
}
