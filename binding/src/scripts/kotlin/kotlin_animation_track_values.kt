package test.project

import godot.api.Animation
import godot.api.VariantType
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.trackGetOwnedKeyValue
import godot.scripting.valueTrackInterpolateOwned

class KotlinAnimationTrackValues : Node() {
    private var first: RefCounted? = null
    private var sampled: RefCounted? = null
    private var packet: Map<*, *>? = null

    fun read_tracks(animation: Animation): Boolean {
        first = animation.trackGetOwnedKeyValue(this, 0L, 0L) as? RefCounted
        sampled = animation.valueTrackInterpolateOwned(this, 0L, 0.25) as? RefCounted
        packet = animation.trackGetOwnedKeyValue(this, 1L, 0L) as? Map<*, *>
        val recorded = first ?: return false
        val interpolated = sampled ?: return false
        return recorded.ownsReference && interpolated.ownsReference &&
            recorded.instanceId == interpolated.instanceId && recorded.className == "Gradient" && payload_ok()
    }

    fun rejects_tracks(animation: Animation): Boolean =
        animation.trackGetOwnedKeyValue(this, 0L, 9L) == null &&
            animation.trackGetOwnedKeyValue(this, -1L, 0L) == null &&
            animation.valueTrackInterpolateOwned(this, 0L, Double.NaN) == null &&
            animation.valueTrackInterpolateOwned(this, 2L, 0.0) == null

    fun payload_ok(): Boolean {
        val value = packet ?: return false
        val packed = value["packed"] as? PackedArray ?: return false
        val typed = value["typed"] as? FileDictionarySnapshot ?: return false
        return packed.variantType == VariantType.PACKED_BYTE_ARRAY && packed == listOf(32L, 255L) &&
            typed.keyType == VariantType.INT && typed.valueType == VariantType.STRING && typed[-2L] == "frame"
    }

    fun survived(): Boolean = first?.isAlive == true && sampled?.isAlive == true && payload_ok()

    fun release_tracks(): Boolean {
        val recorded = first ?: return false
        val interpolated = sampled ?: return false
        if (!recorded.ownsReference || !interpolated.ownsReference) return false
        recorded.release()
        val independent = !recorded.ownsReference && interpolated.ownsReference && interpolated.isAlive
        interpolated.release()
        val released = !interpolated.ownsReference
        first = null
        sampled = null
        packet = null
        return independent && released
    }
}
