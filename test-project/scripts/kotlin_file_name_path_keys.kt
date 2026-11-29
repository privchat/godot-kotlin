package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.Vector2
import godot.scripting.PackedArray
import godot.scripting.NodePath
import godot.scripting.StringName

class KotlinFileNamePathKeys : Node() {
    fun copy_dictionary(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val dictionary = try {
            input.getVar() as? Map<*, *> ?: return false
        } finally {
            input.close()
            input.release()
        }
        val names = dictionary["names"] as? FileDictionarySnapshot ?: return false
        val paths = (dictionary["list"] as? List<*>)?.singleOrNull() as? FileDictionarySnapshot ?: return false
        val verified = dictionary[StringName("雪/name")] == "name" && dictionary["雪/name"] == null &&
            dictionary[NodePath("same")] == "path" && dictionary["same"] == "text" &&
            names.keyType == VariantType.STRING_NAME && names.valueType == VariantType.NODE_PATH &&
            names[StringName("雪")] == NodePath("Branch:property") &&
            paths.keyType == VariantType.NODE_PATH && paths.valueType == VariantType.STRING_NAME &&
            paths[NodePath("Branch:property")] == StringName("雪")
        val compoundArrays = dictionary["array_keys"] as? FileDictionarySnapshot ?: return false
        val compoundDictionaries = dictionary["dictionary_keys"] as? FileDictionarySnapshot ?: return false
        val content = "Root/雪:field"
        val alias = NodePath("Root//雪:field")
        val name = StringName(content)
        val pathArray = ArrayDictionaryKey(listOf(alias))
        val directArray = ArrayDictionaryKey(listOf(NodePath(content)), VariantType.NODE_PATH)
        val pathDictionary = DictionaryVariantKey.create(listOf("value" to alias))
        val nameDictionary = DictionaryVariantKey.create(listOf("value" to name), VariantType.STRING, VariantType.STRING_NAME)
        val pathRead = compoundArrays.keys.filterIsInstance<ArrayDictionaryKey>().firstOrNull { it == pathArray }
        val nameRead = compoundDictionaries.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == nameDictionary }
        val compound = pathArray == directArray && pathArray.hashCode() == directArray.hashCode() &&
            compoundArrays[pathArray] == "path" && pathRead?.elementType == VariantType.NODE_PATH &&
            compoundArrays[ArrayDictionaryKey(listOf(content))] == "text" &&
            compoundArrays[ArrayDictionaryKey(listOf(name))] == "name" &&
            compoundArrays[ArrayDictionaryKey(listOf(nameDictionary))] == "nested name" &&
            compoundDictionaries[pathDictionary] == "path" && compoundDictionaries[nameDictionary] == "name" &&
            nameRead?.valueType == VariantType.STRING_NAME &&
            compoundDictionaries[DictionaryVariantKey.create(listOf("value" to content))] == "text"
        val shapes = dictionary["shapes"] as? Map<*, *> ?: return false
        val rounded = Vector2(1.25 + 1e-12, 2.0)
        val vectorArray = ArrayDictionaryKey(listOf(rounded), VariantType.VECTOR2)
        val packedDictionary = DictionaryVariantKey.create(listOf("value" to PackedArray.int32(listOf(4L))))
        val typedVector = DictionaryVariantKey.create(listOf("value" to rounded), VariantType.STRING, VariantType.VECTOR2)
        if (shapes.size != 54 || shapes[vectorArray] != VariantType.VECTOR2.value ||
            shapes[ArrayDictionaryKey(listOf(Vector2(Double.NaN, 0.0)))] != VariantType.VECTOR2.value ||
            shapes[typedVector] != VariantType.VECTOR2.value || shapes[packedDictionary] != VariantType.PACKED_INT32_ARRAY.value) return false
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return verified && compound && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_collisions(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            if (!output.storeVar(mapOf<Any, String>("same" to "text", NodePath("same") to "path"))) return false
            val before = output.getPosition()
            val textEqual = runCatching {
                output.storeVar(mapOf<Any, String>("雪" to "text", StringName("雪") to "name"))
            }.isFailure
            val pathEqual = runCatching {
                output.storeVar(listOf(mapOf(NodePath("Root//Child:field") to "one", NodePath("Root/Child:field") to "two")))
            }.isFailure
            val oversizedPath = runCatching { ArrayDictionaryKey(listOf(NodePath("x".repeat(1025)))) }.isFailure
            val oversizedName = runCatching {
                DictionaryVariantKey.create(listOf("name" to StringName("x".repeat(1025))))
            }.isFailure
            val wrongType = runCatching {
                DictionaryVariantKey.create(listOf("name" to NodePath("Root:field")), valueType = VariantType.STRING_NAME)
            }.isFailure
            val packedBudget = runCatching {
                DictionaryVariantKey.create(listOf("bytes" to PackedArray.bytes(List(256) { 1L })))
            }.isFailure
            val scalarNaN = runCatching { ArrayDictionaryKey(listOf(Double.NaN)) }.isFailure
            return packedBudget && scalarNaN && textEqual && pathEqual && oversizedPath && oversizedName && wrongType && output.getPosition() == before
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_oversized_compound_paths(source: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        try {
            for (tail in listOf("path-tail", "name-tail", "packed-tail", "budget-tail")) {
                if (!runCatching { input.getVar() }.isFailure || input.getVar() != tail) return false
            }
            return true
        } finally {
            input.close()
            input.release()
        }
    }
}
