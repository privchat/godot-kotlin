package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GodotError
import godot.api.OS

class KotlinGltfImportPolicy : GLTFDocumentExtension() {
    fun _import_post_parse(state: GLTFState): GodotError {
        OS.getEnvironment("GODOT_KOTLIN_GLTF_IMPORT_PARSE_ERROR").toLongOrNull()?.let { return GodotError(it) }
        val nodes = state.getNodes(this)
        try {
            if (nodes.any { it?.getOriginalName() == "ForbiddenAsset" }) {
                println("GLTF_IMPORT_POLICY_CALLBACK reject")
                return GodotError.ERR_INVALID_DATA
            }
            for (node in nodes) {
                if (node?.getOriginalName() == "SourceAsset") node.setName("ApprovedAsset")
            }
            println("GLTF_IMPORT_POLICY_CALLBACK allow")
            return GodotError.OK
        } finally {
            nodes.forEach { it?.release() }
        }
    }
}
