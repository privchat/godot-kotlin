package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.api.GodotError
import godot.api.OS
import godot.scripting.Node
import godot.scripting.Vector3

class KotlinGltfExportConversion : GLTFDocumentExtension() {
    fun _convert_scene_node(state: GLTFState, gltfNode: GLTFNode, sceneNode: Node) {
        if (sceneNode.name != "ConversionAnchor") return
        val previous = gltfNode.position
        gltfNode.position = Vector3(11.0, previous.y, previous.z)
        println("GLTF_EXPORT_CONVERSION_CALLBACK converted")
    }

    fun _export_post_convert(state: GLTFState, root: Node): GodotError {
        OS.getEnvironment("GODOT_KOTLIN_GLTF_EXPORT_CONVERT_ERROR").toLongOrNull()?.let { return GodotError(it) }
        if (root.name != "ExportRoot") return GodotError.OK
        val nodes = state.getNodes(this)
        try {
            val anchor = nodes.singleOrNull { it?.originalName == "ConversionAnchor" } ?: return GodotError.OK
            val previous = anchor.position
            if (previous.x != 11.0) return GodotError.ERR_INVALID_DATA
            anchor.position = Vector3(previous.x, 22.0, previous.z)
            println("GLTF_EXPORT_CONVERSION_CALLBACK post")
            return GodotError.OK
        } finally {
            nodes.forEach { it?.release() }
        }
    }

    fun _export_preserialize(state: GLTFState): GodotError {
        OS.getEnvironment("GODOT_KOTLIN_GLTF_EXPORT_PRESERIALIZE_ERROR").toLongOrNull()?.let { return GodotError(it) }
        val nodes = state.getNodes(this)
        try {
            val anchor = nodes.singleOrNull { it?.originalName == "ConversionAnchor" } ?: return GodotError.OK
            val previous = anchor.position
            if (previous.x != 11.0 || previous.y != 22.0) return GodotError.ERR_INVALID_DATA
            anchor.position = Vector3(previous.x, previous.y, 33.0)
            println("GLTF_EXPORT_CONVERSION_CALLBACK serialize")
            return GodotError.OK
        } finally {
            nodes.forEach { it?.release() }
        }
    }
}
