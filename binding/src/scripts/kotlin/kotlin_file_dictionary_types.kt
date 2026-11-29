package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.GodotObject
import godot.scripting.RefCounted
import godot.scripting.getOwnedVar
import godot.scripting.RID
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
        val (snapshot, objects) = try {
            if (!runCatching { input.getVar(true) }.isFailure || input.getVar() != "script-tail") return false
            if (!runCatching { input.getVar() }.isFailure || input.getVar() != "id-tail") return false
            val schema = input.getVar(true) as? FileDictionarySnapshot ?: return false
            val values = input.getVar(true) as? FileDictionarySnapshot ?: return false
            schema to values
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
                return copy_owned(source, output)
            } finally {
                output.close()
                output.release()
            }
        } finally {
            restored.free()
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
