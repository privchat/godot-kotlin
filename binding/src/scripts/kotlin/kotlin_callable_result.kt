package test.project

import godot.api.VariantType
import godot.scripting.Callable
import godot.scripting.FileDictionarySnapshot
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted

class KotlinCallableResult : Node() {
    private var resource: RefCounted? = null
    private var action: Callable? = null
    private var expired: Callable? = null

    fun read_results(
        compute: Callable,
        nil: Callable,
        resourceFactory: Callable,
        actionFactory: Callable,
    ): Boolean {
        expired = compute
        val result = compute.callResult(this, 7L) as? Map<*, *> ?: return false
        val packed = result["packed"] as? PackedArray ?: return false
        val typed = result["typed"] as? FileDictionarySnapshot ?: return false
        resource = resourceFactory.callResult(this) as? RefCounted
        action = actionFactory.callResult(this) as? Callable
        return result["computed"] == 21L && packed.variantType == VariantType.PACKED_BYTE_ARRAY &&
            packed == listOf(0L, 255L) && typed.keyType == VariantType.INT && typed.valueType == VariantType.STRING &&
            typed[-7L] == "payload" && nil.callResult(this) == null &&
            resource?.ownsReference == true && action?.isRetained == true
    }

    fun resource_id(): Long = resource?.instanceId ?: 0L

    fun invoke_returned(): Boolean = action?.callResult(this, "ReturnedAction") == 37L

    fun reject_expired(): Boolean {
        val callable = expired ?: return false
        return !callable.isValid() && runCatching { callable.callResult(this, 1L) }.isFailure
    }

    fun release_results(): Boolean {
        val droppedResource = resource?.release() == true
        val droppedAction = action?.release() == true
        resource = null
        action = null
        return droppedResource && droppedAction
    }
}
