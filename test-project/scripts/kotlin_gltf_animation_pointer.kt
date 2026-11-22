package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFObjectModelProperty
import godot.api.GLTFState
import godot.api.VariantType
import godot.api.asGLTFObjectModelProperty
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.PackedStringArray
import godot.scripting.RefCounted
import godot.scripting.StringName

class KotlinGltfAnimationPointer : GLTFDocumentExtension() {
    private val mappings = mutableListOf<RefCounted>()

    fun kotlin_state(): String = "script=KotlinGltfAnimationPointer"

    fun _export_object_model_property(
        state: GLTFState,
        nodePath: NodePath,
        node: Node,
        gltfIndex: Long,
        target: GodotObject,
        targetDepth: Long,
    ): GLTFObjectModelProperty? {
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
    ): GLTFObjectModelProperty? {
        val path = split.values
        val partial = partialPaths.singleOrNull() ?: return null
        if (path.size != 4 || path[0] != "nodes" || path[1].toLongOrNull()?.let { it >= 0L } != true ||
            path[2] != "extras" || path[3] != "horizontal_offset" || partial.path.isEmpty()
        ) return null
        return newMapping { appendPathToProperty(partial, StringName("h_offset")) }
    }

    // Return dispatch gives Godot its own reference. Release these independent author-owned leases after use.
    fun release_pointer_mappings(): List<Long> = mappings.map { it.instanceId }.also {
        mappings.forEach { mapping -> mapping.release() }
        mappings.clear()
    }

    private fun newMapping(configure: GLTFObjectModelProperty.() -> Unit): GLTFObjectModelProperty {
        val owner = Godot.instantiateRef("GLTFObjectModelProperty", this)
        try {
            val mapping = owner.asGLTFObjectModelProperty()
            mapping.setTypes(VariantType.FLOAT, GLTFObjectModelProperty.GLTFObjectModelType.FLOAT)
            mapping.configure()
            mappings.add(owner)
            return mapping
        } catch (failure: Throwable) {
            owner.release()
            throw failure
        }
    }
}
