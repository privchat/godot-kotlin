package test.project

import godot.api.SceneState
import godot.api.asResourceOrNull
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.getOwnedConnectionBinds
import godot.scripting.getOwnedNodePropertyValue

class KotlinSceneStateSnapshotOwner : Node() {
    private var property: RefCounted? = null
    private var compound: Map<*, *>? = null
    private var binds: List<Any?> = emptyList()

    fun capture(state: SceneState, node: Long, single: Long, nested: Long, scalar: Long, connection: Long): Boolean {
        property = state.getOwnedNodePropertyValue(this, node, single) as? RefCounted
        compound = state.getOwnedNodePropertyValue(this, node, nested) as? Map<*, *>
        binds = state.getOwnedConnectionBinds(this, connection)
        return state.getOwnedNodePropertyValue(this, node, scalar) == 41L && still_readable()
    }

    private fun named(value: Any?, name: String): Boolean {
        val resource = value as? RefCounted ?: return false
        return resource.ownsReference && resource.asResourceOrNull()?.resourceName == name
    }

    private fun packed(value: Any?, shape: PackedArray): Boolean =
        value is PackedArray && value.variantType == shape.variantType && value == shape

    fun still_readable(): Boolean {
        val dictionary = compound ?: return false
        val aliases = dictionary["shared"] as? List<*> ?: return false
        val packets = dictionary["packets"] as? List<*> ?: return false
        val boundDictionary = binds.getOrNull(2) as? Map<*, *> ?: return false
        return named(property, "prefab-shared") && dictionary["route"] == NodePath("Actor:position") &&
            aliases.size == 2 && aliases[0] === aliases[1] && aliases[0] !== property &&
            named(aliases[0], "prefab-shared") && packets.size == 2 &&
            packed(packets[0], PackedArray.bytes(listOf(6L, 0L, 255L))) &&
            packed(packets[1], PackedArray.int32(listOf(9L, -2L))) &&
            binds.size == 3 && binds[0] !== property && named(binds[0], "prefab-shared") &&
            packed(binds[1], PackedArray.bytes(listOf(6L, 0L, 255L))) &&
            boundDictionary["offset"] == 5L && named(boundDictionary["resource"], "prefab-binds")
    }

    fun legacy_path(state: SceneState, node: Long, single: Long, connection: Long): Boolean {
        val oldProperty = runCatching { state.getNodePropertyValue(node, single) }.getOrNull()
        val oldBinds = runCatching { state.getConnectionBinds(connection) }.getOrNull()
        return oldProperty !is RefCounted && oldBinds.isNullOrEmpty()
    }

    fun reject_indices(state: SceneState, node: Long, single: Long, connection: Long): Boolean {
        val shared = property ?: return false
        val before = shared.referenceCount
        val failures = listOf(
            runCatching { state.getOwnedNodePropertyValue(GodotScript(), node, single) }.exceptionOrNull(),
            runCatching { state.getOwnedConnectionBinds(GodotScript(), connection) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, -1, single) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, state.getNodeCount(), single) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, node, -1) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, node, state.getNodePropertyCount(node)) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, Long.MAX_VALUE, single) }.exceptionOrNull(),
            runCatching { state.getOwnedNodePropertyValue(this, node, 1L shl 32) }.exceptionOrNull(),
            runCatching { state.getOwnedConnectionBinds(this, -1L) }.exceptionOrNull(),
            runCatching { state.getOwnedConnectionBinds(this, state.getConnectionCount()) }.exceptionOrNull(),
            runCatching { state.getOwnedConnectionBinds(this, 1L shl 32) }.exceptionOrNull(),
        )
        return failures.take(2).all { it is IllegalStateException } &&
            failures.drop(2).all { it is IllegalArgumentException } &&
            shared.referenceCount == before && still_readable()
    }

    fun reject_unsupported(state: SceneState, propertyIndex: Long, resource: RefCounted): Boolean {
        val count = resource.referenceCount
        val propertyFailure = runCatching { state.getOwnedNodePropertyValue(this, 0L, propertyIndex) }.isFailure
        val bindFailure = runCatching { state.getOwnedConnectionBinds(this, 0L) }.isFailure
        return propertyFailure && bindFailure && resource.referenceCount == count && still_readable()
    }

    fun release_all(): Boolean {
        val dictionary = compound ?: return false
        val shared = (dictionary["shared"] as List<*>).first() as RefCounted
        val bound = (binds[2] as Map<*, *>)["resource"] as RefCounted
        val leases = listOf(requireNotNull(property), shared, binds[0] as RefCounted, bound)
        val valid = leases.all { it.ownsReference }
        for (lease in leases) {
            lease.release()
            lease.release()
        }
        property = null
        compound = null
        binds = emptyList()
        return valid && leases.none { it.ownsReference }
    }
}
