package test.project

import godot.api.FileAccess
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
        val disjoint = dictionary[7L] == "integer" && dictionary["7"] == "text"
        val nested = ((dictionary["nested"] as? List<*>)?.singleOrNull() as? Map<*, *>)?.get(-9L) == "inside"
        val nil = dictionary.containsKey(0L) && dictionary[0L] == null
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return width && disjoint && nested && nil && output.storeVar(dictionary)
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
            val wrongKind = runCatching { output.storeVar(listOf(mapOf(true to "unsupported"))) }.isFailure
            val duplicate = runCatching {
                output.storeVar(mapOf<Any, String>(1 to "narrow", 1L to "wide"))
            }.isFailure
            return wrongKind && duplicate && output.getPosition() == before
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
