package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.api.GodotError
import godot.scripting.GltfNodeJson
import godot.scripting.GltfNodeJson.Value
import godot.scripting.Node
import godot.scripting.PackedStringArray

class KotlinGltfExtension : GLTFDocumentExtension() {
    private var lastNodeJson: GltfNodeJson? = null

    fun kotlin_state(): String = "script=KotlinGltfExtension"

    fun _import_preflight(state: GLTFState, extensions: PackedStringArray): GodotError =
        if (state.instanceId != 0L && "EXT_kotlin_probe" in extensions.values) GodotError.OK else GodotError.ERR_SKIP

    fun _import_node(state: GLTFState, gltfNode: GLTFNode, json: GltfNodeJson, node: Node): GodotError {
        if (state.instanceId == 0L || gltfNode.instanceId == 0L) return GodotError.ERR_INVALID_PARAMETER
        val marker = marker(json) ?: return GodotError.OK
        lastNodeJson = json
        node.name = marker
        return GodotError.OK
    }

    fun kotlin_snapshot_marker(): String = lastNodeJson?.let(::marker).orEmpty()

    private fun marker(json: GltfNodeJson): String? {
        val extras = (json["extras"] as? Value.Object)?.value ?: return null
        val payload = extras["payload"] as? Value.Array ?: return null
        if (payload.size != 3 || payload[0] != Value.Flag(true) || payload[1] != Value.Nil) return null
        val score = (payload[2] as? Value.Object)?.value?.get("score")
        if (score != Value.Number(2.5)) return null
        return (extras["marker"] as? Value.Text)?.value
    }
}
