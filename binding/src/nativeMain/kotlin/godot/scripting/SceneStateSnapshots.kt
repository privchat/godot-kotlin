@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.SceneState
import godot.binding.ContainerNesting
import godot.binding.EngineCall
import godot.binding.NodeAccess
import godot.binding.OwnedRefs
import godot.binding.SArg

/**
 * Reads the stored property from a packed scene without instantiating it.
 *
 * The bounded Variant snapshot retains RefCounted values for [owner] and preserves packed values.
 * Nested references are retained once per object for this read. An invalid index refuses the call.
 */
fun SceneState.getOwnedNodePropertyValue(owner: GodotScript, nodeIndex: Long, propertyIndex: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(nodeIndex in 0 until getNodeCount()) { "SceneState node index is out of range" }
    require(propertyIndex in 0 until getNodePropertyCount(nodeIndex)) { "SceneState property index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "SceneState", "get_node_property_value", 678354945L, 2,
        SArg.Number(nodeIndex), SArg.Number(propertyIndex), preservePacked = true)
}

/**
 * Returns a persistent connection's stored bound arguments in order, with reference leases for [owner].
 *
 * An invalid connection index or an unsupported Variant shape refuses the entire read.
 */
fun SceneState.getOwnedConnectionBinds(owner: GodotScript, connectionIndex: Long): List<Any?> {
    OwnedRefs.requireOwner(owner)
    require(connectionIndex in 0 until getConnectionCount()) { "SceneState connection index is out of range" }
    var result: List<Any?> = emptyList()
    val location = "SceneState.get_connection_binds"
    ContainerNesting.allowing(fileKeys = true) {
        NodeAccess.callGenerated(instanceId, "SceneState", "get_connection_binds", 663333327L, 1,
            listOf(SArg.Number(connectionIndex))) { answer ->
            check(answer is SArg.Items && answer.packedType == null) { "$location did not return a readable Array" }
            result = EngineCall.retainVariantAnswer(owner, answer, preservePacked = true) { location } as List<*>
        }
    }
    return result
}
