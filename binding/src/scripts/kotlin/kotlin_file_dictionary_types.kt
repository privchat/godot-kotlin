package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.RefCounted
import godot.scripting.getOwnedVar
import godot.scripting.RID
import godot.scripting.Node

class KotlinFileDictionaryTypes : Node() {
    fun store_borrowed_compound_keys(node: Node, target: String): Boolean {
        val array = ArrayDictionaryKey(listOf(node, null))
        val dictionary = DictionaryVariantKey.createVariantEntries(listOf(node to "borrowed"))
        val alias = node.asNode()
        val payload = mapOf(array to "array", dictionary to "dictionary")
        if (payload[ArrayDictionaryKey(listOf(alias, null))] != "array" ||
            payload[DictionaryVariantKey.createVariantEntries(listOf(alias to "borrowed"))] != "dictionary") return false
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            if (!output.storeVar(payload)) return false
            val end = output.getPosition()
            node.free()
            return !alias.isAlive && runCatching { output.storeVar(payload) }.isFailure && output.getPosition() == end
        } finally {
            output.close()
            output.release()
        }
    }

    fun copy_borrowed_compound_ids(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val snapshot = try {
            if (runCatching { input.getVar() }.isSuccess) return false
            input.seek(0L)
            val value = input.getOwnedVar(this) as? Map<*, *> ?: return false
            if (input.getPosition() != input.getLength()) return false
            value
        } finally {
            input.close()
            input.release()
        }
        val array = snapshot.keys.filterIsInstance<ArrayDictionaryKey>().singleOrNull() ?: return false
        val dictionary = snapshot.keys.filterIsInstance<DictionaryVariantKey>().singleOrNull() ?: return false
        val arrayId = array.elements.firstOrNull() as? RefCounted ?: return false
        val dictionaryId = dictionary.variantEntries.singleOrNull()?.first as? RefCounted ?: return false
        try {
            if (arrayId === dictionaryId || !arrayId.ownsReference || !dictionaryId.ownsReference ||
                arrayId.className != "EncodedObjectAsID" || dictionaryId.className != "EncodedObjectAsID") return false
            val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
            try {
                if (!output.storeVar(snapshot)) return false
                val end = output.getPosition()
                arrayId.release()
                return !arrayId.ownsReference && dictionaryId.ownsReference &&
                    runCatching { output.storeVar(snapshot) }.isFailure && output.getPosition() == end
            } finally {
                output.close()
                output.release()
            }
        } finally {
            if (arrayId.ownsReference) arrayId.release()
            dictionaryId.release()
        }
    }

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
        val metadata = container[2] as Map<*, *>
        val inner = metadata["dict"] as? FileDictionarySnapshot ?: return false
        val handles = metadata["handles"] as? FileDictionarySnapshot ?: return false
        val obj = metadata["object"] as? FileDictionarySnapshot ?: return false
        val objKeys = metadata["object_keys"] as? FileDictionarySnapshot ?: return false
        val signals = metadata["signals"] as? FileDictionarySnapshot ?: return false
        val tags = inner.valueType == VariantType.DICTIONARY && handles.keyType == VariantType.RID &&
            handles.valueType == VariantType.RID && handles[RID(37L)] == RID(73L) &&
            obj.valueType == VariantType.OBJECT && obj.valueClassName == "EncodedObjectAsID" &&
            obj.containsKey("nil") && obj["nil"] == null && objKeys.keyClassName == "EncodedObjectAsID" &&
            signals.valueType == VariantType.SIGNAL && signals.isEmpty()
        val verified = tags && top.keyType == VariantType.INT && top.valueType == VariantType.STRING && top[-7L] == "example" &&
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
    fun trusted_metadata(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val (snapshot, objects, compound) = try {
            if (!runCatching { input.getVar(true) }.isFailure || input.getVar() != "script-tail") return false
            if (!runCatching { input.getVar() }.isFailure || input.getVar() != "id-tail") return false
            val schema = input.getVar(true) as? FileDictionarySnapshot ?: return false
            val values = input.getVar(true) as? FileDictionarySnapshot ?: return false
            val keys = input.getOwnedVar(this, true) as? Map<*, *> ?: return false
            Triple(schema, values, keys)
        } finally {
            input.close()
            input.release()
        }
        val restored = (objects["saved"] as? GodotObject)?.asNodeOrNull() ?: return false
        try {
            if (snapshot.keyClassName != "Node3D" || snapshot.valueClassName != "Resource" || snapshot.isNotEmpty() ||
                objects.valueClassName != "Node3D" || restored.className != "Node3D") return false
            val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
            try {
                if (!output.storeVar(snapshot, true) || !output.storeVar(objects, true)) return false
                return copy_owned(source, output) && copy_compound(compound, output)
            } finally {
                output.close()
                output.release()
            }
        } finally {
            restored.free()
        }
    }

    private fun copy_compound(compound: Map<*, *>, output: FileAccess): Boolean {
        val array = compound.keys.filterIsInstance<ArrayDictionaryKey>().single { compound[it] == "array" }
        val dict = compound.keys.filterIsInstance<DictionaryVariantKey>().single { compound[it] == "dict" }
        val objectKey = compound.keys.filterIsInstance<DictionaryVariantKey>().single { compound[it] == "object" }
        val keyObject = objectKey.variantEntries.first().first as? RefCounted ?: return false
        val schema = compound.keys.filterIsInstance<ArrayDictionaryKey>().single { compound[it] == "schema" }
        val a = array.elements.first() as? RefCounted ?: return false
        val d = dict.entries.first().second as? RefCounted ?: return false
        val script = (schema.elements[0] as? ArrayDictionaryKey)?.elementScript ?: return false
        if (!script.ownsReference || script !== (schema.elements[1] as? DictionaryVariantKey)?.valueScript ||
            script !== (schema.elements[2] as? DictionaryVariantKey)?.keyScript ||
            array.elementClassName != "Resource" || dict.valueClassName != "Resource" ||
            objectKey.keyClassName != "Resource" || !keyObject.ownsReference) return false
        val alias = d.retainFor(this)
        val keyAlias = keyObject.retainFor(this)
        try {
            if (compound[ArrayDictionaryKey(listOf(a, null))] != "array" ||
                compound[DictionaryVariantKey.create(listOf("asset" to alias, "nil" to null))] != "dict" ||
                compound[DictionaryVariantKey.create(listOf("asset" to a, "nil" to null))] != null ||
                compound[DictionaryVariantKey.createVariantEntries(listOf(keyAlias to "object", null to "empty"))] != "object" ||
                compound[DictionaryVariantKey.createVariantEntries(listOf(a to "object", null to "empty"))] != null ||
                !output.storeVar(compound, true)) return false
            val end = output.getPosition()
            keyObject.release()
            if (keyObject.ownsReference || !keyAlias.ownsReference) return false
            return runCatching { output.storeVar(compound, true) }.isFailure && output.getPosition() == end
        } finally {
            keyAlias.release()
            alias.release()
            d.release()
            a.release()
            script.release()
        }
    }

    private fun copy_owned(source: String, output: FileAccess): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        try {
            val schema = input.getOwnedVar(this, true) as? FileDictionarySnapshot ?: return false
            val script = schema.keyScript ?: return false
            try {
                if (!script.ownsReference || script !== schema.valueScript || input.getVar() != "script-tail") return false
                val ids = input.getOwnedVar(this) as? FileDictionarySnapshot ?: return false
                val id = ids["live"] as? RefCounted ?: return false
                try {
                    if (!id.ownsReference || id.className != "EncodedObjectAsID" || input.getVar() != "id-tail") return false
                    if (!output.storeVar(schema, true) || !output.storeVar(ids)) return false
                } finally {
                    id.release()
                }
                val afterWrite = output.getPosition()
                if (runCatching { output.storeVar(ids) }.isSuccess || output.getPosition() != afterWrite) return false
            } finally {
                script.release()
            }
            val before = output.getPosition()
            return runCatching { output.storeVar(schema, true) }.isFailure && output.getPosition() == before
        } finally {
            input.close()
            input.release()
        }
    }

}
