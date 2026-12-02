package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFObjectModelProperty
import godot.api.GLTFState
import godot.api.VariantType
import godot.scripting.GltfObjectModelMapping
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.PackedStringArray
import godot.scripting.StringName

class KotlinGltfPointerOwnership : GLTFDocumentExtension() {
    private val mappingIds = mutableListOf<Long>()

    fun kotlin_state(): String = "script=KotlinGltfPointerOwnership"

    fun _export_object_model_property(
        state: GLTFState,
        nodePath: NodePath,
        node: Node,
        gltfIndex: Long,
        target: GodotObject,
        targetDepth: Long,
    ): GltfObjectModelMapping? {
        if (node.className != "Camera3D" || target.instanceId != node.instanceId ||
            nodePath.path.substringAfter(':', "") != "h_offset" || targetDepth != 0L || gltfIndex < 0L
        ) return null
        return newMapping {
            setJsonPointers(listOf(listOf("nodes", gltfIndex.toString(), "extras", "horizontal_offset")))
        }
    }

    fun _import_object_model_property(
        state: GLTFState,
        split: PackedStringArray,
        partialPaths: List<NodePath>,
    ): GltfObjectModelMapping? {
        val path = split.values
        val partial = partialPaths.singleOrNull() ?: return null
        if (path.size != 4 || path[0] != "nodes" || path[1].toLongOrNull()?.let { it >= 0L } != true ||
            path[2] != "extras" || path[3] != "horizontal_offset" || partial.path.isEmpty()
        ) return null
        return newMapping { appendPathToProperty(partial, StringName("h_offset")) }
    }

    fun pointer_mapping_ids(): List<Long> = mappingIds.toList()

    // The shared probe can clear the baseline's lease list. This plan already returned each ticket.
    fun release_pointer_mappings() { mappingIds.clear() }

    private fun newMapping(configure: GLTFObjectModelProperty.() -> Unit): GltfObjectModelMapping =
        GltfObjectModelMapping { mapping ->
            mappingIds.add(mapping.instanceId)
            mapping.setTypes(VariantType.FLOAT, GLTFObjectModelProperty.GLTFObjectModelType.FLOAT)
            mapping.configure()
            true
        }
}
