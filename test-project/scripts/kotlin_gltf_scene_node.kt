package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.api.Node3D
import godot.api.asNode3D
import godot.api.getChildCount
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.Node
import godot.api.GodotError
import godot.scripting.StringName

class KotlinGltfSceneNode : GLTFDocumentExtension() {
    fun kotlin_state(): String = "script=KotlinGltfSceneNode"

    fun _generate_scene_node(state: GLTFState, gltfNode: GLTFNode, sceneParent: Node?): Node3D? {
        if (state.instanceId == 0L || gltfNode.originalName != "AuthoredMarker") return null
        val marker = Godot.instantiate("Marker3D").asNode3D()
        marker.setMeta(StringName("authored_context"), if (sceneParent == null) "root" else "child")
        return marker
    }

    fun _import_post(state: GLTFState, root: Node?): GodotError {
        if (state.instanceId == 0L || root == null) return GodotError.ERR_INVALID_PARAMETER
        root.setMeta(StringName("imported_children"), root.getChildCount())
        return GodotError.OK
    }
}
