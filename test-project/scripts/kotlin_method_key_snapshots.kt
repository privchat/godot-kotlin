package test.project

import godot.api.Animation
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.insertMethodTrackKey
import godot.scripting.methodTrackGetKeySnapshot

class KotlinMethodKeySnapshots : Node() {
    fun transfer(source: Animation, target: Animation, expectedId: Long): Boolean {
        val key = source.methodTrackGetKeySnapshot(this, 0, 0) ?: return false
        val metadata = key.arguments[0] as? Map<*, *> ?: return false
        val asset = metadata["asset"] as? RefCounted ?: return false
        try {
            source.trackRemoveKey(0, 0)
            val levels = key.arguments[1] as? PackedArray
            val bytes = metadata["channels"] as? PackedArray
            if (key.time != 0.25 || key.transition != 0.75 || key.method.text != "collect" ||
                key.arguments.size != 3 || key.arguments[2] != null ||
                levels?.variantType != VariantType.PACKED_FLOAT64_ARRAY || levels != listOf(1.125, -3.75) ||
                bytes?.variantType != VariantType.PACKED_BYTE_ARRAY || bytes != listOf(17L, 127L, 255L) ||
                asset.instanceId != expectedId || !asset.ownsReference || asset !== metadata["repeat"]
            ) return false
            return target.insertMethodTrackKey(0, key.time, key.method, key.arguments, key.transition) == 0L
        } finally {
            asset.release()
        }
    }

    fun reject_invalid(source: Animation): Boolean {
        val overwide = 1L shl 32
        val legacy = runCatching { source.methodTrackGetParams(0, 0) }.exceptionOrNull()
        return legacy is IllegalStateException && legacy.message?.contains("RefCounted") == true &&
            source.methodTrackGetKeySnapshot(this, -1, 0) == null &&
            source.methodTrackGetKeySnapshot(this, 0, -1) == null &&
            source.methodTrackGetKeySnapshot(this, overwide, 0) == null &&
            source.methodTrackGetKeySnapshot(this, 0, overwide) == null &&
            source.methodTrackGetKeySnapshot(this, 1, 0) == null
    }
}
