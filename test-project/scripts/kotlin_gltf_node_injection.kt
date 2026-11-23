package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GodotError
import godot.api.asGLTFNode
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Vector3

class KotlinGltfNodeInjection : GLTFDocumentExtension() {
    fun kotlin_state(): String = "script=KotlinGltfNodeInjection"

    fun _import_pre_generate(state: GLTFState): GodotError {
        val nodes = state.getNodes(this)
        try {
            if (nodes.singleOrNull()?.originalName != "InjectAnchor") return GodotError.OK
        } finally {
            nodes.forEach { it?.release() }
        }

        val lease = Godot.instantiateRef("GLTFNode", this)
        try {
            val child = lease.asGLTFNode()
            child.resourceName = "InjectedChild"
            child.originalName = "InjectedChild"
            child.position = Vector3(5.0, 6.0, 7.0)
            child.setMeta(StringName("author_injected"), true)
            val index = state.appendGltfNode(child, null, 0L)
            return if (index == 1L) GodotError.OK else GodotError.ERR_INVALID_DATA
        } finally {
            // GLTFState holds its own counted reference after append.
            lease.release()
        }
    }
}
