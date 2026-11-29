package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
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
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return verified && output.storeVar(dictionary)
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
            return textEqual && pathEqual && output.getPosition() == before
        } finally {
            output.close()
            output.release()
        }
    }
}
